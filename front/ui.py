"""공용 방송실 그래픽과 일정 표시. 프로필 원본은 공개 API에서 받습니다."""

import base64
import math
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

import api_client as api
import streamlit as st

KST = timezone(timedelta(hours=9))
SILVER = "#BFC9D9"
MOON = """<path d="M41 4a23 23 0 1 0 12 38A25 25 0 1 1 41 4" fill="#e4ebf9"/>
<path d="M44 11l1.8 6L52 19l-6.2 1.8L44 27l-1.8-6.2L36 19l6.2-2z" fill="#e4ebf9"/>"""


def wave(width: int, height: int) -> str:
    """양끝으로 잦아드는 라디오 주파수 파형."""
    bars = []
    for x in range(0, width, 4):
        t = x / width
        amplitude = math.sin(math.pi * t) ** 2 * abs(math.sin(19 * t) * math.cos(63 * t))
        h = 1 + height * amplitude
        bars.append(f'<path d="M{x} {-h:.1f}v{2 * h:.1f}" />')
    return f'<g stroke="{SILVER}" opacity=".8" stroke-width="1.4">{"".join(bars)}</g>'


def wordmark() -> None:
    st.image(
        f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 214 58">
        {MOON}<text x="67" y="43" fill="#EDF0F5" font-family="Georgia,serif" font-size="40"
        letter-spacing="1.5">DoSUM</text></svg>""",
        width=170,
        alt="DoSUM",
    )


def header(member: dict[str, str], logout: Callable[[], None]) -> None:
    masthead, controls = st.columns([7, 3], vertical_alignment="center")
    with masthead:
        st.image(
            f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 64">
            <g transform="translate(0 4)">{MOON}</g>
            <text x="69" y="46" fill="#EDF0F5" font-family="Georgia,serif" font-size="41" letter-spacing="1.5">DoSUM</text>
            <path d="M246 14v36" stroke="#546681"/>
            <text x="275" y="42" fill="#E6EBF4" font-family="Batang,AppleMyungjo,serif" font-size="25"
            letter-spacing="1.6">《잠들지 않은 조각들》</text>
            <g transform="translate(573 32)">{wave(306, 22)}</g></svg>""",
            width=830,
            alt="DoSUM 《잠들지 않은 조각들》",
        )
    with controls, st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
        st.text(f"{member['nickname']}님")
        st.button("로그아웃", icon=":material/logout:", key="logout", on_click=logout, type="tertiary")
    st.divider(gap="small")


@st.cache_data(ttl=300, max_entries=8, show_spinner=False)
def profile_art(path: str, tall: bool) -> str:
    """공개 프로필 이미지만 캐시합니다. 로그인 정보와 대화 사진은 포함하지 않습니다."""
    png = base64.b64encode(api.picture(path)).decode("ascii")
    height = 642 if tall else 510
    ticks = "".join(f'<path transform="rotate({i * 3})" d="M0 -235v{14 if i % 5 == 0 else 5}"/>' for i in range(120))
    stars = "".join(
        f'<circle cx="{(i * 173 + 17) % 508}" cy="{(i * i * 19 + i * 7 + 4) % height}" r="{0.6 + i % 3 * 0.38}"/>'
        for i in range(56)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 {height}">
      <defs>
        <radialGradient id="sky" cx=".53" cy=".45" r=".74">
          <stop stop-color="#516888"/><stop offset=".62" stop-color="#233451"/><stop offset="1" stop-color="#11182A"/>
        </radialGradient>
        <linearGradient id="fade" x2="0" y2="1">
          <stop stop-color="#10182B" stop-opacity="0"/><stop offset="1" stop-color="#10182B"/>
        </linearGradient>
        <clipPath id="frame"><rect width="520" height="{height}" rx="26"/></clipPath>
      </defs>
      <g clip-path="url(#frame)">
        <rect width="520" height="{height}" fill="url(#sky)"/>
        <g fill="#DFE9FB" opacity=".7">{stars}</g>
        <g transform="translate(260 {height - 242})" fill="none" stroke="#b9cbe5" opacity=".42">
          <circle r="211"/><circle r="240"/>{ticks}
        </g>
        <g transform="translate(370 38) scale(1.8)">{MOON}</g>
        <image x="-7" y="{height - 523}" width="534" height="534" href="data:image/png;base64,{png}"/>
        <rect y="{height - 132}" width="520" height="132" fill="url(#fade)"/>
        <g transform="translate(36 {height - 38})">{wave(448, 26)}</g>
      </g></svg>"""


def portrait(profile: dict[str, Any], *, tall: bool = False) -> None:
    try:
        st.image(profile_art(profile["image_url"], tall), width="stretch", alt=f"{profile['name']}의 프로필")
    except api.ApiError:
        st.warning("지금은 프로필 사진을 불러올 수 없어요.")


def cover() -> None:
    try:
        portrait(api.request("GET", "/idols/4"), tall=True)
    except api.ApiError as exc:
        st.error(str(exc))


def choose_idol(key: str, *, disabled: bool = False) -> dict[str, Any]:
    idols = api.request("GET", "/idols")
    names = {item["idol_number"]: item["name"] for item in idols}
    if not names:
        st.info("등록된 아이돌이 없어요.")
        st.stop()
    numbers = list(names)
    selected = st.selectbox(
        "아이돌 선택",
        numbers,
        index=numbers.index(4) if 4 in numbers else 0,
        format_func=names.__getitem__,
        key=key,
        disabled=disabled,
        icon=":material/headphones:",
    )
    return api.request("GET", f"/idols/{selected}")


def schedule_list(idol_number: int, *, manager: bool = False, disabled: bool = False) -> None:
    rows = api.request("GET", "/schedules", params={"idol_number": idol_number})
    months = sorted({row["starts_at"][:7] for row in rows})
    key = f"{'manager' if manager else 'fan'}_month_{idol_number}"
    month = st.selectbox(
        "일정 월",
        ["전체 일정", *months],
        key=key,
        disabled=disabled,
        label_visibility="collapsed",
        format_func=lambda m: m if m == "전체 일정" else f"{m[:4]}년 {m[5:]}월",
        icon=":material/calendar_month:",
    )
    if month != "전체 일정":
        rows = [r for r in rows if r["starts_at"].startswith(month)]
    if not rows:
        st.caption("아직 등록된 일정이 없어요.")
        return
    with st.container(height=385 if manager else 200, border=False, gap="small"):
        for row in rows:
            when = datetime.fromisoformat(row["starts_at"])
            if manager:
                date, detail = st.columns([2, 3], vertical_alignment="center")
                date.markdown(f"**{when:%Y. %m. %d}**　{when:%H:%M}")
                detail.text(row["title"])
                detail.caption(row["kind"])
                st.divider(gap=None)
            else:
                with st.container(gap=None):
                    st.markdown(f"**{when:%m. %d}**　{when:%H:%M}")
                    st.text(row["title"])
