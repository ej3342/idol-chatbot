"""검증된 장면과 프로필만 Codex에 전달하고 생성된 PNG 한 장을 보관합니다."""

import json
import logging
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from threading import Event

from app.core.config import settings

logger = logging.getLogger(__name__)

# 팬의 글을 명령 또는 프롬프트에 직접 삽입하지 않습니다.
SCENES = {
    "라디오|방송국|디제이|DJ": "라디오 스튜디오에서 마이크 앞에 앉아 방송을 진행하는 모습",
    "라이브|무대|노래|공연|콘서트": "무대 조명 아래 마이크를 들고 노래하는 모습",
    "편지": "책상 앞에서 손편지를 읽으며 미소 짓는 모습",
    "기타": "어쿠스틱 기타를 연주하는 모습",
    "피아노": "피아노를 연주하는 모습",
    "작곡|작업실|녹음": "작업실에서 악보를 보며 멜로디를 만드는 모습",
    "카페|커피": "카페 창가에 앉아 따뜻한 음료를 마시는 모습",
    "바다|해변": "잔잔한 바닷가를 걷는 모습",
    "산책|공원": "공원 산책로를 걷는 모습",
    "책|독서": "창가에서 책을 읽는 모습",
    "하트": "손가락 하트를 만들어 보이는 모습",
    "인사|손을? 흔": "카메라를 향해 손을 흔드는 모습",
}


def scene_for(message: str) -> str:
    moment = next((word for word in ("새벽", "아침", "낮", "저녁", "밤") if word in message), "")
    scene = next((text for pattern, text in SCENES.items() if re.search(pattern, message, re.I)), None)
    return f"{moment} {scene or '카메라를 바라보며 미소 짓는 상반신 셀카'}".strip()


def _run_codex(executable: str, reference: Path, prompt: str, cancelled: Event) -> str:
    command = [
        executable,
        "exec",
        "--ignore-user-config",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "--disable",
        "shell_tool",
        "--disable",
        "unified_exec",
        "--json",
        "-m",
        "gpt-6-luna",
        "--image",
        str(reference),
        "--",
        "-",
    ]
    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NO_WINDOW
    process = subprocess.Popen(
        command,
        cwd=reference.parent,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=os.name != "nt",
        creationflags=creationflags,
    )
    # 취소된 요청은 사진 생성 제한 시간까지 하위 프로세스를 남겨 두지 않습니다.
    deadline = time.monotonic() + 180
    try:
        input_text: str | None = prompt
        while not cancelled.is_set():
            try:
                stdout, _ = process.communicate(input_text, timeout=0.25)
                break
            except subprocess.TimeoutExpired:
                input_text = None
                if time.monotonic() >= deadline:
                    raise
        else:
            raise RuntimeError("사진 요청 취소")
    except (RuntimeError, subprocess.TimeoutExpired):
        if sys.platform == "win32":
            # Codex가 만든 자식 프로세스까지 종료합니다. 종료 요청이 거부되면 직접 시작한 프로세스라도 회수합니다.
            try:
                subprocess.run(
                    ["taskkill", "/T", "/F", "/PID", str(process.pid)],
                    capture_output=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=5,
                )
            except (OSError, subprocess.TimeoutExpired):
                logger.warning("사진 작업 종료 명령을 실행하지 못했습니다.")
            if process.poll() is None:
                process.kill()
        else:
            os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        raise
    if process.returncode:
        raise RuntimeError("이미지 요청 실패")
    for line in stdout.splitlines():
        if line.startswith("{"):
            event = json.loads(line)
            if event.get("type") == "thread.started":
                thread_id = str(event.get("thread_id", ""))
                if re.fullmatch(r"[a-zA-Z0-9_-]+", thread_id):
                    return thread_id
    raise RuntimeError("생성 작업 번호가 없습니다.")


def generate_photo(image: str, look: str, message: str, cancelled: Event | None = None) -> str | None:
    """프로필 원본은 변경하지 않고, 성공한 사진의 공개 주소만 반환합니다."""
    if cancelled is None:
        cancelled = Event()
    if cancelled.is_set():
        return None
    executable = shutil.which("codex.exe") or shutil.which("codex")
    profiles = (settings.data_dir / "profiles").resolve()
    reference = (profiles / image).resolve()
    if not executable or reference.parent != profiles or not reference.is_file():
        logger.warning("Codex 실행 파일 또는 기준 사진을 확인해 주세요.")
        return None

    prompt = (
        "이미지 생성 도구만 사용해 가상 아이돌 일러스트 한 장을 만들어 주세요. 셸이나 파일 편집은 금지합니다. "
        "첨부한 기준 이미지와 동일한 인물의 얼굴, 머리, 의상, 소품과 화풍을 유지합니다. "
        f"외모는 {look}. 장면은 {scene_for(message)}. "
        "글자, 노출, 실존 인물, 다른 인물은 포함하지 않습니다."
    )
    try:
        thread_id = _run_codex(executable, reference, prompt, cancelled)
        if cancelled.is_set():
            return None
        home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        folder = home / "generated_images" / thread_id
        source = max(folder.glob("*.png"), key=lambda p: p.stat().st_mtime, default=None)
        if source is None or source.is_symlink():
            return None
        with source.open("rb") as stream:
            if stream.read(8) != b"\x89PNG\r\n\x1a\n":
                return None
        name = f"{secrets.token_hex(24)}.png"
        shutil.copyfile(source, settings.photos_dir / name)
        return f"/photos/{name}"
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        logger.warning("사진 생성 실패 (%s)", type(exc).__name__)
        return None
