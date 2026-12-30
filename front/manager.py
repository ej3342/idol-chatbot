"""매니저만 사용할 수 있는 편성 화면. 등록 권한은 API에서도 검사합니다."""

from datetime import datetime, timedelta

import api_client as api
import streamlit as st
import ui

if st.session_state.get("member", {}).get("role") != "manager":
    st.error("매니저 권한이 필요합니다.")
    st.stop()

entry, lineup = st.columns([2, 3], gap="large")
with entry:
    st.header("새 일정 등록", anchor=False)
    profile = ui.choose_idol("manager_idol")
    number = profile["idol_number"]
    with st.form(f"schedule_{number}", border=False):
        title = st.text_input("일정 제목", placeholder="잠들지 않은 조각들", key="event_title")
        kind = st.selectbox(
            "일정 종류", ["라이브 방송", "팬미팅", "신곡 공개", "콘서트"], accept_new_options=True, key="event_kind"
        )
        now = datetime.now(ui.KST)
        date_column, time_column = st.columns(2)
        day = date_column.date_input("날짜", value=now.date() + timedelta(days=1), key="event_day")
        start = time_column.time_input("시작 시각 (한국)", value="23:00", step=60, key="event_time")
        submitted = st.form_submit_button("일정 등록", type="primary", icon=":material/add:", width="stretch")
    if submitted:
        if not title.strip() or not kind or not kind.strip() or not day or not start:
            st.warning("제목, 종류, 날짜와 시각을 모두 입력해 주세요.")
        else:
            starts_at = datetime.combine(day, start).isoformat(timespec="minutes")
            try:
                api.request(
                    "POST",
                    "/manager/schedules",
                    token=st.session_state["token"],
                    data={
                        "idol_number": number,
                        "title": title.strip(),
                        "kind": kind.strip(),
                        "starts_at": starts_at,
                    },
                )
            except api.ApiError as exc:
                if exc.status == 401:
                    raise
                st.error(str(exc))
            else:
                st.session_state[f"manager_month_{number}"] = "전체 일정"
                st.success("일정을 등록했어요. 팬 방송실에서도 확인할 수 있어요.")

with lineup:
    st.header(f"{profile['name']}의 일정", anchor=False)
    ui.schedule_list(number, manager=True)
