"""로그인 및 팬 가입."""

import api_client as api
import streamlit as st
import ui

st.session_state.setdefault("auth_mode", "로그인")
if "registered" in st.session_state:
    st.session_state["auth_mode"] = "로그인"
    st.session_state["login_id"] = st.session_state.pop("registered")

st.space("medium")
with st.container(horizontal_alignment="center"):
    with st.container(width=1040):
        art, account = st.columns([1.15, 1], gap="large", vertical_alignment="center")
        with art:
            ui.cover()
        with account:
            ui.wordmark()
            st.header("잠들지 않은 조각들", anchor=False)
            st.caption("심야 라디오 DJ 이온과 나누는 오늘의 이야기")
            st.space("small")
            mode = st.segmented_control(
                "계정 선택",
                ["로그인", "회원가입"],
                required=True,
                key="auth_mode",
                label_visibility="collapsed",
                width="stretch",
            )
            signup = mode == "회원가입"
            if notice := st.session_state.pop("notice", None):
                st.info(notice)
            with st.form("signup" if signup else "login", border=False, clear_on_submit=True):
                username = st.text_input("아이디", key="signup_id" if signup else "login_id", autocomplete="username")
                password = st.text_input(
                    "비밀번호",
                    type="password",
                    key="account_password",
                    autocomplete="new-password" if signup else "current-password",
                )
                nickname = st.text_input("닉네임", key="signup_name") if signup else ""
                submit = st.form_submit_button(
                    "팬으로 가입하기" if signup else "로그인", type="primary", width="stretch"
                )
            if submit:
                try:
                    credentials = {"username": username.strip(), "password": password}
                    if signup:
                        api.request("POST", "/auth/signup", data={**credentials, "nickname": nickname.strip()})
                        st.session_state["registered"] = username.strip()
                        st.session_state["notice"] = "가입이 완료됐어요. 새 계정으로 로그인해 주세요."
                    else:
                        result = api.request("POST", "/auth/login", data=credentials)
                        st.session_state["token"] = result["access_token"]
                    st.rerun()
                except api.ApiError as exc:
                    st.error(str(exc))
