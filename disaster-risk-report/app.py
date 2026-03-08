import streamlit as st
import folium
from streamlit_folium import st_folium
import requests
import os
import json
from dotenv import load_dotenv
from mlit_client import fetch_all_data, ANALYSIS_CATEGORIES
from gemini_analyzer import analyze_comprehensive

# 環境変数の読み込み
load_dotenv()

# アプリのページ設定
st.set_page_config(
    page_title="中古マンション総合分析レポート",
    page_icon="�",
    layout="wide",
)

st.title("🏠 中古マンション購入 総合分析レポート")
st.caption("国土交通省 不動産情報ライブラリMCP × Gemini AI ― 25種のデータを一括取得・AI分析")


# ─── ユーティリティ ───
def geocode_address(address):
    """住所から緯度経度を取得する（国土地理院API）"""
    url = f"https://msearch.gsi.go.jp/address-search/AddressSearch?q={address}"
    try:
        response = requests.get(url)
        if response.status_code == 200:
            data = response.json()
            if data and len(data) > 0:
                lon, lat = data[0]["geometry"]["coordinates"]
                return lat, lon
    except Exception as e:
        st.error(f"ジオコーディングエラー: {e}")
    return None, None


def score_color_and_label(score):
    """スコアに応じた色とラベルを返す"""
    if score >= 80:
        return "green", "優良"
    elif score >= 60:
        return "orange", "標準"
    elif score >= 40:
        return "#e67e22", "注意"
    else:
        return "red", "要警戒"


# ─── セッションステート初期化 ───
if "lat" not in st.session_state:
    st.session_state.lat = 35.681236
if "lon" not in st.session_state:
    st.session_state.lon = 139.767125
if "selected_address" not in st.session_state:
    st.session_state.selected_address = ""

# ═══════════════════════════════════════════════════════════════
# サイドバー
# ═══════════════════════════════════════════════════════════════
# APIキーは.envから読み込み
mlit_api_key = os.getenv("MLIT_API_KEY", "")
gemini_api_key = os.getenv("GEMINI_API_KEY", "")

with st.sidebar:
    st.header("🔍 住所検索")
    search_query = st.text_input("例: 東京都千代田区丸の内1-1")
    if st.button("検索して地図を移動"):
        if search_query:
            lat, lon = geocode_address(search_query)
            if lat and lon:
                st.session_state.lat = lat
                st.session_state.lon = lon
                st.session_state.selected_address = search_query
                st.rerun()
            else:
                st.warning("住所が見つかりませんでした。")

    st.divider()
    st.header("📊 分析カテゴリ")
    st.caption("MCPが提供する25種のAPIから、必要なカテゴリを選択")

    selected_categories = []
    for key, cat in ANALYSIS_CATEGORIES.items():
        default = key == "disaster_risk"
        if st.checkbox(
            f"{cat['icon']} {cat['name']}",
            value=default,
            help=cat["description"],
        ):
            selected_categories.append(key)

# ═══════════════════════════════════════════════════════════════
# メイン画面
# ═══════════════════════════════════════════════════════════════

# ── Step 1: 地図で場所を選択 ──
st.subheader("1. 調査したい場所を地図で選択")
st.markdown("地図上をクリックするか、サイドバーで住所を検索してください。")

m = folium.Map(location=[st.session_state.lat, st.session_state.lon], zoom_start=15)
folium.Marker(
    [st.session_state.lat, st.session_state.lon],
    popup="選択地点",
    icon=folium.Icon(color="red", icon="info-sign"),
).add_to(m)

map_data = st_folium(m, height=400, width=700)

if map_data.get("last_clicked"):
    clicked_lat = map_data["last_clicked"]["lat"]
    clicked_lon = map_data["last_clicked"]["lng"]
    if clicked_lat != st.session_state.lat or clicked_lon != st.session_state.lon:
        st.session_state.lat = clicked_lat
        st.session_state.lon = clicked_lon
        st.session_state.selected_address = "地図で選択された地点"
        st.rerun()

st.info(
    f"📍 選択中の地点: 緯度 {st.session_state.lat:.6f}, "
    f"経度 {st.session_state.lon:.6f}　({st.session_state.selected_address})"
)

# ── 選択中カテゴリの表示 ──
if selected_categories:
    cat_names = [
        f"{ANALYSIS_CATEGORIES[c]['icon']} {ANALYSIS_CATEGORIES[c]['name']}"
        for c in selected_categories
    ]
    api_count = sum(
        len(ANALYSIS_CATEGORIES[c]["apis"]) for c in selected_categories
    )
    st.success(f"分析対象: {' / '.join(cat_names)}（計 {api_count} API）")
else:
    st.warning("サイドバーで分析カテゴリを1つ以上選択してください。")

# ── Step 2: 分析実行 ──
if st.button("🔍 この地点を総合分析する", type="primary", disabled=not selected_categories):
    if not mlit_api_key or not gemini_api_key:
        st.error("APIキーが設定されていません。.envファイルを確認してください。")
    elif not selected_categories:
        st.error("分析カテゴリを1つ以上選択してください。")
    else:
        try:
            # ── MCP経由でデータ一括取得 ──
            with st.spinner("📡 MLIT MCP Server 経由でデータ一括取得中..."):
                mcp_data = fetch_all_data(
                    mlit_api_key,
                    st.session_state.lat,
                    st.session_state.lon,
                    selected_categories,
                )

            if "error" in mcp_data:
                st.error(f"データ取得エラー: {mcp_data['error']}")
            else:
                st.success("✅ MCPからデータの一括取得が完了しました。")

                # 不動産情報ライブラリの地図URLを表示
                map_url = mcp_data.get("map_url", "")
                if map_url:
                    st.markdown(f"🗺️ [不動産情報ライブラリで地図を見る]({map_url})")

                # 取得データのサマリ表示
                api_results = mcp_data.get("api_results", {})
                if api_results:
                    cols = st.columns(min(len(api_results), 4))
                    for i, (api_name, api_info) in enumerate(api_results.items()):
                        col = cols[i % len(cols)]
                        if not isinstance(api_info, dict):
                            col.metric(api_name, "N/A")
                            continue
                        status = api_info.get("status", "error")
                        if status == "error":
                            col.metric(api_name, "取得失敗")
                        else:
                            count = api_info.get("feature_count", 0)
                            if count > 0:
                                col.metric(api_name, f"{count}件", delta="要確認", delta_color="inverse")
                            else:
                                col.metric(api_name, "該当なし", delta="安全", delta_color="normal")

                # 取得した生データ
                with st.expander("📦 取得した生データを見る（デバッグ用）"):
                    st.json(mcp_data)

                st.divider()

                # ── Gemini AI 分析 ──
                with st.spinner("🤖 Gemini AI が総合分析中..."):
                    address_label = (
                        st.session_state.selected_address
                        or f"緯度{st.session_state.lat:.6f}, 経度{st.session_state.lon:.6f}"
                    )
                    analysis = analyze_comprehensive(
                        gemini_api_key, mcp_data, address_label, selected_categories
                    )

                # ── Step 3: 分析結果 ──
                st.subheader("2. AI総合分析レポート")

                # 総合スコア
                total_score = analysis.get("score", 0)
                color, label = score_color_and_label(total_score)
                st.markdown(
                    f"### 総合スコア: "
                    f"<span style='color:{color}; font-size:2.2em; font-weight:bold;'>"
                    f"{total_score} / 100</span>"
                    f"　<span style='color:{color}; font-size:1.2em;'>({label})</span>",
                    unsafe_allow_html=True,
                )

                # カテゴリ別スコア
                cat_scores = analysis.get("category_scores", {})
                if cat_scores:
                    score_cols = st.columns(len(cat_scores))
                    for i, (cat_key, cat_score) in enumerate(cat_scores.items()):
                        cat_info = ANALYSIS_CATEGORIES.get(cat_key, {})
                        c, l = score_color_and_label(cat_score)
                        score_cols[i].markdown(
                            f"**{cat_info.get('icon', '')} {cat_info.get('name', cat_key)}**"
                        )
                        score_cols[i].markdown(
                            f"<span style='color:{c}; font-size:1.8em; font-weight:bold;'>"
                            f"{cat_score}</span> / 100",
                            unsafe_allow_html=True,
                        )

                st.divider()

                # レポート本文
                st.markdown(analysis.get("report", "レポートが生成できませんでした。"))

        except Exception as e:
            import traceback
            st.error(f"予期せぬエラー: {str(e)}")
            with st.expander("エラー詳細（デバッグ用）"):
                st.code(traceback.format_exc())
