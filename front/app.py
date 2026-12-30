"""DoSUM 방송실. 인증 상태에 따라 접근할 수 있는 페이지만 구성합니다."""

import api_client as api
import streamlit as st
import ui

st.set_page_config(layout="wide", page_icon=":material/bedtime:")


def sign_out() -> None:
    st.session_state.clear()


try:
    token = st.session_state.get("token")
    if token:
        member = api.request("GET", "/auth/me", token=token)
        st.session_state["member"] = member
        pages = [
            st.Page("fan.py", title="팬 방송실", icon=":material/radio:", help="대화와 사진, 일정과 기억을 확인합니다.")
        ]
        if member["role"] == "manager":
            pages.append(
                st.Page(
                    "manager.py",
                    title="일정 관리",
                    icon=":material/calendar_month:",
                    help="아이돌 일정을 등록하고 확인합니다.",
                )
            )
        page = st.navigation(pages, position="top" if len(pages) > 1 else "hidden")
        ui.header(member, sign_out)
    else:
        page = st.navigation(
            [st.Page("auth.py", title="DoSUM · 잠들지 않은 조각들", icon=":material/bedtime:")], position="hidden"
        )
    page.run()
except api.ApiError as exc:
    if exc.status == 401 and st.session_state.get("token"):
        sign_out()
        st.session_state["notice"] = str(exc)
        st.rerun()
    st.error(str(exc))
    if st.button("다시 연결", icon=":material/refresh:"):
        st.rerun()
