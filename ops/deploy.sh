#!/usr/bin/env bash
# 강제 명령에서 검증된 main 커밋을 받아, 같은 Compose 프로젝트의 컨테이너만 전환한다.
set -euo pipefail
umask 077
cd "$HOME/idol-chatbot"
sha=${1:?commit required}
[[ $sha =~ ^[a-f0-9]{40}$ ]]
test "$(git rev-parse FETCH_HEAD)" = "$sha"
test -s .env
exec 9>.git/ion-deploy.lock
flock -n 9
registry=ghcr.io/ej3342/idol-chatbot
envdir=$(mktemp -d)
trap 'rm -f "$envdir/config.json"; rmdir "$envdir"' EXIT
# 임시 읽기 토큰을 표준 입력에서만 받는다. VM의 기존 Docker 로그인 설정은 건드리지 않는다.
docker --config "$envdir" login ghcr.io -u ej3342 --password-stdin >/dev/null
docker --config "$envdir" pull "$registry:$sha"
release="$PWD/.git/ion-releases/$sha"
mkdir -p "$release"
git archive "$sha" compose.yaml nginx.conf | tar -xf - -C "$release"
ln -sfn "$PWD/.env" "$release/.env"
compose() {
  docker compose --project-name idol-chatbot --file "$1" "${@:2}"
}
old=$(compose "$PWD/compose.yaml" ps -q app)
test -n "$old"
oldfile=$(docker inspect -f '{{ index .Config.Labels "com.docker.compose.project.config_files" }}' "$old")
case "$oldfile" in
  "$PWD/compose.yaml"|"$PWD/.git/ion-releases/"*/compose.yaml) test -f "$oldfile" ;;
  *) echo "기존 구성 파일을 확인할 수 없어 중단합니다."; exit 1 ;;
esac
oldtag="rollback-${old:0:12}"
docker image tag "$(docker inspect -f '{{.Image}}' "$old")" "$registry:$oldtag"
oldtime=$(curl -fsS --max-time 6 http://127.0.0.1:8001/version | python3 -c 'import json,sys;print(json.load(sys.stdin)["deployed_at"])')
# 대화 내용이나 사용자 ID는 읽지 않고, 배포 전 마지막 대화 번호 이하의 행 수를 비교한다.
history() {
  docker exec "$1" python -c 'import sqlite3,sys
db=sqlite3.connect("file:/app/var/idol.db?mode=ro",uri=True)
print(*db.execute("SELECT COALESCE(MAX(chat_number),0),COUNT(*) FROM chats WHERE chat_number<=?",(int(sys.argv[1]),)).fetchone())' "$2"
}
prior=$(history "$old" 9223372036854775807)
export IMAGE_TAG="$sha" DEPLOYED_AT="$(date -u +%FT%TZ)"
compose "$release/compose.yaml" config -q
rollback() {
  trap - ERR INT TERM
  set +e
  echo "검증 실패. 이전 이미지와 설정으로 복구합니다."
  export IMAGE_TAG="$oldtag" DEPLOYED_AT="$oldtime"
  if compose "$oldfile" up -d --no-build --pull never --force-recreate --wait --wait-timeout 100 && curl -fsS --retry 5 --retry-connrefused --retry-delay 2 http://127.0.0.1:8001/health; then
    echo "기존 버전을 복구했습니다."
  else
    echo "복구 확인 실패. VM에서 기존 컨테이너를 확인하세요." >&2
  fi
  exit 1
}
trap rollback ERR INT TERM
compose "$release/compose.yaml" up -d --no-build --pull never --force-recreate --wait --wait-timeout 120 || rollback
curl -fsS --max-time 10 --retry 5 --retry-connrefused --retry-delay 2 http://127.0.0.1:8001/health | python3 -c 'import json,sys; sys.exit(json.load(sys.stdin).get("status")!="ok")'
curl -fsS --max-time 10 http://127.0.0.1:8001/version | python3 -c 'import json,sys; v=json.load(sys.stdin); print(v); sys.exit(v.get("git_sha")!=sys.argv[1])' "$sha"
current=$(compose "$release/compose.yaml" ps -q app)
after=$(history "$current" "${prior%% *}")
test "$after" = "$prior"
if [[ $prior == "0 0" ]]; then echo "배포 전 저장된 대화가 없었습니다."; else echo "배포 전 대화 행 보존 확인"; fi
docker image tag "$registry:$sha" "$registry:latest"
trap - ERR INT TERM
echo "챗봇 배포 완료"
