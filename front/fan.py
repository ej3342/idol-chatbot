"""팬 방송실. 모든 개인 기록은 현재 로그인한 회원과 선택한 아이돌 기준으로 다시 읽습니다."""

from contextlib import closing

import api_client as api
import streamlit as st
import ui

PHOTO_STATUS = "잠시만 기다려 주세요. 지금의 순간을 사진에 담고 있어요."


def queue_message(idol_number: int) -> None:
    st.session_state["pending_chat"] = (idol_number, st.session_state[f"message_{idol_number}"])


def show_reply(idol_number: int, message: str, token: str) -> dict[str, str | None]:
    progress = st.empty()
    progress.caption("···")
    answer = st.empty()
    showing_progress = True
    text = ""
    with closing(api.stream_chat(idol_number, message, token)) as events:
        for event, value in events:
            if event == "status":
                showing_progress = True
                with progress.container(gap="small"):
                    st.text(value)
                    if value == PHOTO_STATUS:
                        st.image(
                            f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 36">
                            <g transform="translate(0 18)">{ui.wave(260, 16)}</g></svg>""",
                            width=260,
                            alt="사진을 준비하는 방송실 주파수",
                        )
            elif event == "token":
                if showing_progress:
                    progress.empty()
                    showing_progress = False
                text += value or ""
                answer.text(text)
            elif event == "done":
                return {"message": message, "reply": text, "photo_url": value}
    raise api.ApiError(api.INTERRUPTED)


token = st.session_state["token"]
# 입력은 한 번만 꺼냅니다. 완료 후 재실행이나 기록 조회로 POST를 반복하지 않습니다.
target, message = st.session_state.pop("pending_chat", (None, ""))
if target != st.session_state.get("fan_idol"):
    message = ""
sending = bool(message.strip())
profile_area, conversation, journal = st.columns([1, 2, 1], gap="medium")
with profile_area:
    profile = ui.choose_idol("fan_idol", disabled=sending)
    number = profile["idol_number"]
    name = profile["name"]
    ui.portrait(profile)
    st.subheader(f"{name}  ·  {profile['age']}세", anchor=False)
    st.text(profile["world"])
    with st.expander("프로필 더 보기", icon=":material/person:"):
        st.caption("성격")
        st.text(profile["personality"])
        st.caption("좋아하는 것")
        st.text(" · ".join(profile["likes"]))
        st.caption("입버릇")
        st.text(profile["catchphrase"])

with conversation:
    st.subheader(f"{name}에게 보내는 사연", anchor=False)
    # done 직후 한 번만 완성된 대화를 사용하고, 이후에는 서버에서 다시 읽습니다.
    records = st.session_state.pop(f"completed_{number}", None)
    if records is None:
        records = api.request("GET", f"/chats/{number}", token=token)
    transcript = st.container(height=430, border=True, autoscroll=True, key=f"history_{number}")
    with transcript:
        if not records and not sending:
            with st.container(height=385, border=False, vertical_alignment="center", horizontal_alignment="center"):
                st.image(
                    f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 408 92">
                    <g transform="translate(0 46)">{ui.wave(150, 18)}</g>
                    <g transform="translate(172 14)">{ui.MOON}</g>
                    <g transform="translate(258 46)">{ui.wave(150, 18)}</g></svg>""",
                    width=305,
                    alt="",
                )
                st.markdown("### 오늘 밤, 어떤 이야기를 나눌까요?", text_alignment="center", anchors=False)
                st.caption("“다음 라이브 언제야?”라고 물어보세요.")
        for row in records:
            with st.chat_message("user", avatar=":material/person:"):
                st.text(row["message"])
            with st.chat_message(name, avatar=":material/bedtime:"):
                st.text(row["reply"])
                if row["photo_url"]:
                    try:
                        st.image(api.picture(row["photo_url"]), width=240, alt=f"{name}이 보낸 사진")
                    except api.ApiError:
                        st.caption("사진을 불러오지 못했어요. 잠시 후 새로고침해 주세요.")

    if error := st.session_state.pop("chat_error", None):
        st.warning(error)
    if message and not sending:
        st.warning("공백만 보낼 수 없어요.")
    st.chat_input(
        f"{name}에게 메시지 보내기",
        key=f"message_{number}",
        submit_mode="disable",
        disabled=sending,
        on_submit=queue_message,
        args=(number,),
    )
    st.caption("사진은 하루 세 장까지 받을 수 있어요. 한국 시각 자정에 다시 시작해요.")

with journal:
    st.subheader("방송 일정", anchor=False)
    ui.schedule_list(number, disabled=sending)
    st.divider(gap="small")
    st.subheader(f"{name}의 기억", anchor=False)
    notes = api.request("GET", "/memos", token=token, params={"idol_number": number})
    if not notes:
        st.caption("대화에서 나눈 근황과 취향이 여기에 남아요.")
    else:
        with st.container(height=195, border=False):
            for note in notes:
                memo_id = note["memo_number"]
                with st.container(border=True, gap="small"):
                    st.text(note["content"])
                    if sending:
                        continue
                    if st.session_state.get("confirm_delete") == memo_id:
                        st.caption("이 기억을 지울까요? 대화 기록은 남아요.")
                        with st.container(horizontal=True):
                            if st.button("삭제 확인", key=f"delete_{memo_id}", type="primary"):
                                api.request("DELETE", f"/memos/{memo_id}", token=token)
                                st.session_state.pop("confirm_delete", None)
                                st.rerun()
                            if st.button("취소", key=f"cancel_{memo_id}"):
                                st.session_state.pop("confirm_delete", None)
                                st.rerun()
                    elif st.button("기억 삭제", icon=":material/delete:", type="tertiary", key=f"ask_{memo_id}"):
                        st.session_state["confirm_delete"] = memo_id
                        st.rerun()

if sending:
    with transcript:
        with st.chat_message("user", avatar=":material/person:"):
            st.text(message)
        with st.chat_message(name, avatar=":material/bedtime:"):
            try:
                completed = show_reply(number, message, token)
                st.session_state[f"completed_{number}"] = [*records, completed]
            except api.ApiError as exc:
                if exc.status == 401:
                    raise
                st.session_state["chat_error"] = str(exc)
    st.rerun()
