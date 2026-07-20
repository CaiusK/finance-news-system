"""
Phase 4b - 前端展示层

前端只通过HTTP请求调用API接口层（app/api.py），不直接导入agent/数据库相关模块，
保持"前端-后端"职责分离。
"""

import requests
import streamlit as st

API_URL = "http://localhost:8000/ask"

st.set_page_config(page_title="财经新闻雷达", page_icon="📈")
st.title("📈 财经新闻雷达")
st.caption("输入公司名或关心的问题，Agent会自动判断走精确统计还是语义检索")

question = st.text_input("你想问什么？", placeholder="例如：宁德时代最近有什么好消息")

if st.button("提问", type="primary") and question:
    with st.spinner("Agent思考中..."):
        try:
            resp = requests.post(API_URL, json={"question": question}, timeout=30)
            resp.raise_for_status()
            result = resp.json()
        except requests.exceptions.ConnectionError:
            st.error("连接不上API服务，请确认后端已启动：uvicorn app.api:app --reload")
            st.stop()
        except Exception as e:
            st.error(f"请求失败: {e}")
            st.stop()

    timing = result.get("timing", {})
    total_ms = timing.get("total_ms")
    if total_ms is not None:
        st.caption(f"⏱️ 本次用时 {total_ms / 1000:.2f} 秒")
        with st.expander("查看分阶段耗时"):
            for stage, ms in timing.items():
                if stage != "total_ms":
                    st.text(f"{stage}: {ms} ms")

    route_label = "🔢 精确统计（SQL）" if result["route"] == "sql" else "🔍 语义检索（RAG）"
    st.markdown(f"**路由方式**: {route_label}")
    if result.get("reasoning"):
        st.caption(f"判断依据: {result['reasoning']}")

    st.markdown("---")
    st.markdown(result["answer"])

    if result.get("sources"):
        st.markdown("---")
        st.markdown("**信息来源**")
        for src in result["sources"]:
            title = src.get("title", "未知标题")
            source_name = src.get("source", "")
            url = src.get("url", "")
            if url:
                st.markdown(f"- [{title}]({url}) — {source_name}")
            else:
                st.markdown(f"- {title} — {source_name}")
