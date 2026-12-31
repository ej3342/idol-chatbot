# 이온 챗봇 API 명세

대상별로 라우터를 나누고 매니저의 쓰기 권한은 별도로 검사합니다. 경로의 번호는 한 대상을 지정하고 쿼리는 목록을 좁힙니다. 번호는 양의 정수, 시간은 한국 시각입니다. 일정과 대화는 예시입니다.

회원 요청에는 Authorization 헤더에 Bearer 토큰을 넣습니다. 공통 인증 함수가 토큰에서 회원을 확인하므로 팬 번호를 직접 보내지 않습니다. 대화와 메모는 회원과 아이돌을 함께 구분합니다. 오류는 detail 필드에 이유를 담습니다. 필수 문자열은 공백만 보낼 수 없습니다.

## 배포 상태와 인증

### `GET /health`

로그인과 서비스 API 키 없이 요청합니다. 앱이 실행 중이면 모델을 호출하지 않고 200과 `{"status":"ok"}`를 반환합니다.

### `GET /version`

로그인과 서비스 API 키 없이 요청합니다. 200 응답의 `git_sha`는 배포한 커밋, `deployed_at`은 배포 시각입니다. 자동 배포 후에는 `main`의 커밋과 비교합니다. VM을 재시작해도 배포 시각은 유지됩니다. 값이 없는 첫 수동 배포에서는 다음과 같이 보입니다.

```json
{"git_sha":"unknown","deployed_at":"unknown"}
```

### 서비스 API 키와 로그인

`requests.http`는 같은 폴더의 `.env`에서 `API_URL`, `SERVICE_API_KEY`, `MANAGER_PASSWORD`를 읽습니다. 매니저는 아이디 `manager`와 현재 환경의 매니저 비밀번호로 로그인합니다. 기존 계정도 새 비밀번호를 적용합니다.

- 일반 대화, 실시간 대화, 매니저 일정 등록의 세 POST 요청에는 `X-API-Key`와 `Authorization` 헤더가 모두 필요합니다. 서비스 키는 Next.js 서버에서만 추가하며 브라우저에 전달하지 않습니다.
- 로그인했어도 서비스 키가 없거나 틀리면 모델 호출이나 일정 등록 전에 401과 `{"detail":"서비스 API 키가 필요합니다."}`를 받습니다.
- 키가 맞아도 로그인이 만료되면 401입니다. 로그인한 팬이 올바른 서비스 키로 일정을 등록하려고 하면 403입니다.
- 지난 대화는 로그인 후 `GET /chats/4`로 확인합니다. 4는 이온의 번호입니다. 이 조회에는 서비스 키가 필요하지 않습니다.
- HTTP로 연결한 실습 환경에서는 인증 정보가 암호화되지 않습니다. 실습 전용 계정을 사용하세요.

## idols　·　아티스트

### `GET /idols`

누구나　/　목록

**요청 예시**

```
없음
```

**응답 예시**

```
[
  {
    "idol_number": 4,
    "name": "이온",
    "image_url": "/profiles/my_idol.png"
  }
]
```

**상태 코드**

- 200 목록

### `GET /idols/{idol_number}`

누구나　/　프로필

**요청 예시**

```
GET /idols/4
```

**응답 예시**

```
{
  "idol_number": 4,
  "name": "이온",
  "age": 25,
  "personality": "가치의 발견자. 사소한 습관에서 장점을 찾고 두서없는 말의 흐름을 짚는다. 때로 호기심에 설명이 길어진다. 위로가 필요할 땐 먼저 듣고 선택을 존중한다.",
  "speaking_style": "닉네임을 부르며 차분한 존댓말로 이야기한다. 가끔 능청스럽게 농담하고 솔직한 이견도 전한다. 억지 질문과 과한 감탄은 피한다. 모르는 사실과 기억은 지어내지 않고 사적 만남과 개인정보 요청은 부드럽게 거절한다. 독점이나 의존을 요구하지 않는다.",
  "world": "DoSUM의 첫 버추얼 아티스트 ION. 생일은 1월 28일. 도섬에 남은 일기와 사진, 잊힌 멜로디에서 태어난 싱어송라이터. 밤이면 《잠들지 않은 조각들》의 DJ로 팬 주파수의 이야기를 듣는다.",
  "look": "섬세하고 중성적인 동양인 남성, 나른한 짙은 갈색 눈과 왼쪽 눈 아래 점, 옅은 미소, 목덜미를 덮는 푸른 흑발 레이어드 헤어, 아이보리 동정과 은빛 자수가 있는 먹빛 생활한복, 은색 초승달 귀걸이, 목에 짙은 회색 헤드폰. 반실사 디지털 일러스트",
  "likes": [
    "새벽의 고요함",
    "손편지와 오래된 사진",
    "빈티지 음향기기",
    "재즈",
    "옷의 구조와 장신구",
    "기록을 연결하는 일"
  ],
  "catchphrase": "그런데 저는 그게 조금 궁금해요.",
  "image_url": "/profiles/my_idol.png"
}
```

**상태 코드**

- 200 조회
- 404 없는 아이돌
- 422 번호 형식 오류

## schedules　·　공개 일정

### `GET /schedules`

누구나　/　두 조건 모두 선택

**요청 예시**

```
GET /schedules?idol_number=4&month=2027-01
```

**응답 예시**

```
[
  {
    "schedule_number": 9,
    "idol_number": 4,
    "title": "잠들지 않은 조각들",
    "kind": "라이브 방송",
    "starts_at": "2027-01-28T23:00"
  }
]
```

**상태 코드**

- 200 목록 또는 빈 배열
- 422 잘못된 번호 또는 연월(YYYY-MM)

## auth　·　계정

### `POST /auth/signup`

누구나　/　팬 가입

**요청 예시**

```
{
  "username": "wave",
  "password": "sample1234",
  "nickname": "피유"
}
```

**응답 예시**

```
{
  "nickname": "피유",
  "role": "fan"
}
```

**상태 코드**

- 201 가입
- 409 중복 아이디
- 422 빈 값 또는 누락

### `POST /auth/login`

누구나　/　로그인

**요청 예시**

```
{
  "username": "wave",
  "password": "sample1234"
}
```

**응답 예시**

```
{
  "access_token": "example",
  "token_type": "bearer"
}
```

**상태 코드**

- 200 발급
- 401 인증 실패
- 422 빈 값 또는 누락

### `GET /auth/me`

회원　/　내 정보

**요청 예시**

```
본문 없음
```

**응답 예시**

```
{
  "nickname": "피유",
  "role": "fan"
}
```

**상태 코드**

- 200 조회 (역할은 fan 또는 manager)
- 401 토큰 누락, 오류 또는 만료

## chats　·　나와 아이돌의 대화

### `POST /chats/{idol_number}`

회원　/　메시지 보내기

Codex가 없는 VM에서 사진을 부탁하면 글로 답하고 200을 반환합니다. 사진이 없으면 `photo_url`은 `null`입니다. 프로필 사진 경로는 `GET /idols/{idol_number}`의 `image_url`입니다.

**요청 예시**

```http
POST /chats/4
X-API-Key: {{$dotenv SERVICE_API_KEY}}
Authorization: Bearer {{fanToken}}
Content-Type: application/json

{"message": "나 다음 주에 면접 봐서 떨려"}
```

**응답 예시**

```
{
  "reply": "피유님, 면접이 다음 주군요. 오늘은 연습보다 긴장부터 좀 풀어 볼까요?",
  "photo_url": null
}
```

**상태 코드**

- 200 답장
- 404 없는 아이돌
- 422 메시지 누락 또는 공백
- 401 서비스 키 누락 또는 오류, 로그인 토큰 누락, 오류 또는 만료
- 422 번호 형식 오류

### `POST /chats/{idol_number}/stream`

회원　/　이온과 실시간 대화

기존 `POST /chats/{idol_number}`는 답장과 사진 주소를 한 번에 돌려줍니다. 새 주소에서는 같은 요청으로 진행 안내와 답장을 차례로 받습니다. 지난 대화는 계속 `GET /chats/{idol_number}`로 조회합니다.

**이온에게 보내는 요청**

```http
POST /chats/4/stream
X-API-Key: {{$dotenv SERVICE_API_KEY}}
Authorization: Bearer {{fanToken}}
Content-Type: application/json
Accept: text/event-stream

{"message": "다음 라이브 언제야?"}
```

이온의 번호는 4입니다. 요청 본문에는 `message`만 보냅니다. 답장에서 팬을 부를 때는 로그인 토큰으로 확인한 회원의 `nickname`을 사용합니다. 예시의 `{nickname}`은 그 값으로 바꿉니다.

검사를 통과하면 200과 함께 `text/event-stream`으로 응답합니다.

**화면이 받는 세 가지 이벤트**

SSE는 한 번의 요청에 서버가 이벤트를 차례로 보내는 방식입니다. `event`는 이벤트 이름, `data`는 화면에서 쓸 JSON 값입니다. 빈 줄로 이벤트를 구분합니다.

| 이벤트 이름 | 데이터 예시 | 전송 시점과 처리 |
|---|---|---|
| `status` | `{"message": "잠시만요. 방송 수첩을 펼쳐 보고 있어요."}` | 도구 실행이 실제로 시작될 때만 안내를 보냅니다. 호출을 계획했거나 기존 결과를 다시 쓸 때는 보내지 않습니다. |
| `token` | `{"text": "{nickname}님, "}` | 답장 조각이 나올 때마다 보냅니다. 첫 조각이 오면 안내를 지우고 공백까지 그대로 이어 붙입니다. |
| `done` | `{"photo_url": "/photos/example.png"}` 또는 `{"photo_url": null}` | 답장 전송과 대화 저장이 정상 완료된 뒤 마지막 이벤트로 한 번만 보냅니다. `photo_url`은 사진 주소이며, 사진이 없으면 `null`입니다. 오류로 중단되거나 연결이 끊기면 보내지 않습니다. |

일정이나 사진을 요청받으면 결과를 확인하고 답합니다. 팬에게 보낼 글만 `token`으로 보내고, 안내나 도구의 내부 출력은 섞지 않습니다. 글 조각을 합치면 지난 대화의 `reply`와 같아야 합니다.

**이온의 진행 안내 문구**

`status`의 `message`에는 닉네임을 붙이지 않고 아래 문구를 그대로 보냅니다.

- **일정 조회**　잠시만요. 방송 수첩을 펼쳐 보고 있어요.
- **사진 생성**　잠시만 기다려 주세요. 지금의 순간을 사진에 담고 있어요.
- **기억 저장**　지금 들려주신 이야기를 제 수첩에 적고 있어요.

**팬의 말에 따라 달라지는 순서**

예시에서는 답장을 두 조각으로 나눴습니다. 실제 조각 수는 달라집니다.

**일반 인사**　“이온님, 안녕하세요!”

`token → token → done (null)`

```
event: token
data: {"text": "{nickname}님, "}

event: token
data: {"text": "어서 오세요. 오늘 밤도 주파수가 잘 맞네요."}

event: done
data: {"photo_url": null}

```

도구가 필요 없는 인사는 바로 답장을 시작합니다.

**일정 조회**　“다음 라이브 언제야?”

`status → token → token → done (null)`

```
event: status
data: {"message": "잠시만요. 방송 수첩을 펼쳐 보고 있어요."}

event: token
data: {"text": "다음 일정은 ‘《잠들지 않은 조각들》 첫 방송’(라이브 방송)이에요. "}

event: token
data: {"text": "한국 시각 2027-01-08 23:00에 시작해요."}

event: done
data: {"photo_url": null}

```

조회가 시작되면 먼저 안내하고 확인한 일정을 보냅니다. 위 일정은 초기 데이터 예시입니다.

**사진 요청**　“방송실 사진 한 장 부탁해요.”

`status → token → token → done (사진 주소)`

```
event: status
data: {"message": "잠시만 기다려 주세요. 지금의 순간을 사진에 담고 있어요."}

event: token
data: {"text": "부탁하신 순간을 "}

event: token
data: {"text": "사진 한 장에 담아 봤어요."}

event: done
data: {"photo_url": "/photos/example.png"}

```

사진을 만들 수 있는지 확인한 뒤 실제로 그리기 직전에 안내를 보냅니다. 하루 세 장을 다 받아 생성이 시작되지 않으면 사진 안내는 생략합니다. 사진 없이 사유를 담은 답장을 정상적으로 전송하고 저장했다면 `done`의 `photo_url`은 `null`입니다.

**요청을 거절할 때**

SSE 응답을 시작하기 전에 서비스 키, 로그인, 입력값, 아이돌 존재 여부를 확인합니다. 실패하면 기존 HTTP 상태 코드와 `detail`이 담긴 JSON을 반환하고 이벤트는 보내지 않습니다.

- 401 서비스 키 누락 또는 오류, 로그인 토큰 누락, 오류 또는 만료
- 404 해당 번호의 아이돌이 없는 경우
- 422 메시지가 누락됐거나 빈 문자열 또는 공백뿐인 경우, 아이돌 번호 형식이 잘못된 경우

**설계 이유와 대안**

**주소를 분리하면** 기존 화면은 계속 같은 JSON 응답을 받습니다. 기존 주소에 `?stream=true`를 붙여도 되지만 한 주소에서 두 응답 형식을 구분해야 합니다.

**이벤트를 셋으로 나누면** 이름만 보고 안내 표시, 글 이어 쓰기, 사진 확인과 종료를 구분할 수 있습니다. `message` 하나로 통일하면 이름은 줄어도 매번 데이터 안에서 종류를 다시 확인해야 합니다.

[FastAPI 공식 문서에서 POST로 SSE 보내기](https://fastapi.tiangolo.com/tutorial/server-sent-events/#sse-with-post)

### `GET /chats/{idol_number}`

회원　/　지난 대화와 사진

**요청 예시**

```
GET /chats/4
```

**응답 예시**

```
[
  {
    "message": "나 다음 주에 면접 봐서 떨려",
    "reply": "피유님, 면접이 다음 주군요. 오늘은 연습보다 긴장부터 좀 풀어 볼까요?",
    "photo_url": null
  },
  {
    "message": "방송 사진 보여줘",
    "reply": "방송실에서 찍었어요.",
    "photo_url": "/photos/example.png"
  }
]
```

**상태 코드**

- 200 시간순 목록
- 404 없는 아이돌
- 401 토큰 누락, 오류 또는 만료
- 422 번호 형식 오류

## memos　·　나에 대한 기록

### `GET /memos`

회원　/　내 메모 · 아이돌 조건 선택

**요청 예시**

```
GET /memos?idol_number=4
```

**응답 예시**

```
[
  {
    "memo_number": 1,
    "idol_number": 4,
    "content": "다음 주 면접 예정"
  }
]
```

**상태 코드**

- 200 목록
- 422 번호 형식 오류
- 401 토큰 누락, 오류 또는 만료

### `DELETE /memos/{memo_number}`

회원　/　내 메모 삭제

**요청 예시**

```
DELETE /memos/1
```

**응답 예시**

```
본문 없음
```

**상태 코드**

- 204 삭제
- 403 다른 회원의 메모
- 404 없는 메모
- 401 토큰 누락, 오류 또는 만료
- 422 번호 형식 오류

## manager　·　매니저 전용

### `POST /manager/schedules`

매니저　/　일정 등록

**요청 예시**

```http
POST /manager/schedules
X-API-Key: {{$dotenv SERVICE_API_KEY}}
Authorization: Bearer {{managerToken}}
Content-Type: application/json

{
  "idol_number": 4,
  "title": "잠들지 않은 조각들",
  "kind": "라이브 방송",
  "starts_at": "2027-01-28T23:00"
}
```

**응답 예시**

```
{
  "schedule_number": 9,
  "idol_number": 4,
  "title": "잠들지 않은 조각들",
  "kind": "라이브 방송",
  "starts_at": "2027-01-28T23:00"
}
```

**상태 코드**

- 201 등록
- 403 올바른 서비스 키를 보낸 팬 계정
- 404 없는 아이돌
- 409 같은 아이돌과 시각
- 422 누락, 공백, 잘못된 번호 또는 시각(YYYY-MM-DDTHH:mm)
- 401 서비스 키 누락 또는 오류, 로그인 토큰 누락, 오류 또는 만료
