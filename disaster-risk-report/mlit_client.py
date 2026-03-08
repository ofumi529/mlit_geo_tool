import asyncio
import json
import os
import sys
import platform
import logging
import threading
from typing import Dict, Any, List, Optional

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

logger = logging.getLogger(__name__)

# MCPサーバーのパス設定
MCP_BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "mlit-geospatial-mcp")
)
MCP_SERVER_SCRIPT = os.path.join(MCP_BASE_DIR, "src", "server.py")

# Windows（ローカル開発）: venvのpython、Linux（Docker）: システムpython
if platform.system() == "Windows":
    MCP_PYTHON = os.path.join(MCP_BASE_DIR, ".venv", "Scripts", "python.exe")
else:
    MCP_PYTHON = sys.executable

# ═══════════════════════════════════════════════════════════════
# 分析カテゴリ定義 ― MCPの全25 APIを5つのカテゴリに整理
# ═══════════════════════════════════════════════════════════════
ANALYSIS_CATEGORIES = {
    "disaster_risk": {
        "name": "災害リスク分析",
        "icon": "🔴",
        "apis": [16, 20, 21, 22, 25],
        "description": "災害危険区域、大規模盛土、地すべり、急傾斜地崩壊、液状化",
        "api_names": {
            16: "災害危険区域",
            20: "大規模盛土造成地マップ",
            21: "地すべり防止地区",
            22: "急傾斜地崩壊危険区域",
            25: "液状化の発生傾向図",
        },
    },
    "urban_planning": {
        "name": "都市計画・法規制",
        "icon": "🏗️",
        "apis": [4, 5, 6, 14, 23, 24],
        "description": "都市計画区域、用途地域、立地適正化、防火地域、地区計画、高度利用地区",
        "api_names": {
            4: "都市計画区域・区域区分",
            5: "用途地域",
            6: "立地適正化計画区域",
            14: "防火・準防火地域",
            23: "地区計画",
            24: "高度利用地区",
        },
    },
    "nearby_facilities": {
        "name": "周辺施設・生活利便性",
        "icon": "🏥",
        "apis": [9, 10, 11, 12, 15, 17, 18],
        "description": "学校、保育園、医療機関、福祉施設、駅、図書館、公共施設",
        "api_names": {
            9: "学校",
            10: "保育園・幼稚園等",
            11: "医療機関",
            12: "福祉施設",
            15: "駅別乗降客数",
            17: "図書館",
            18: "市区町村役場・集会施設等",
        },
    },
    "land_price": {
        "name": "地価・不動産市場",
        "icon": "💰",
        "apis": [1, 3],
        "description": "不動産取引価格、地価公示・地価調査",
        "api_names": {
            1: "不動産取引価格情報",
            3: "地価公示・地価調査",
        },
    },
    "population_school": {
        "name": "人口動態・学区",
        "icon": "👨‍👩‍👧‍👦",
        "apis": [7, 8, 13],
        "description": "小学校区、中学校区、将来推計人口",
        "api_names": {
            7: "小学校区",
            8: "中学校区",
            13: "将来推計人口250mメッシュ",
        },
    },
}


class MlitMcpClient:
    """MLIT Geospatial MCP Serverと通信するクライアント"""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.server_params = StdioServerParameters(
            command=MCP_PYTHON,
            args=[MCP_SERVER_SCRIPT],
            env={
                **os.environ,
                "LIBRARY_API_KEY": self.api_key,
                "PYTHONUNBUFFERED": "1",
                "LOG_LEVEL": "WARNING",
            },
        )

    async def _call_mcp(
        self, lat: float, lon: float, target_apis: List[int], distance: float = 425
    ) -> Dict[str, Any]:
        """MCPサーバーのget_multi_apiツールを呼び出す"""
        async with stdio_client(self.server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                arguments = {
                    "lat": lat,
                    "lon": lon,
                    "target_apis": target_apis,
                    "distance": distance,
                    "save_file": False,
                }

                logger.info(f"MCP呼び出し: lat={lat}, lon={lon}, apis={target_apis}")
                result = await session.call_tool("get_multi_api", arguments)

                if result.content and len(result.content) > 0:
                    return json.loads(result.content[0].text)
                return {"error": "MCPからデータが返されませんでした"}

    def _transform_response(
        self, raw: Dict[str, Any], target_apis: List[int], categories: List[str]
    ) -> Dict[str, Any]:
        """
        MCPの応答をカテゴリ名付きdictに変換する。
        MCPは api_results を配列で返す（target_apis と同じ順番）。
        これを {API名: データ} の形に変換する。
        """
        # MCPサーバーは {"status": "success", "data": {...}} の構造で返す
        if raw.get("status") == "error":
            return {"error": raw.get("data", "不明なエラー")}

        # need_confirmation の場合（save_file が None だった場合）
        if raw.get("status") == "need_confirmation":
            return {"error": raw.get("message", "save_file確認が必要")}

        data = raw.get("data", raw)
        api_results_list = data.get("api_results", [])

        # API番号→名前のマッピングを作成
        api_name_map = {}
        for cat_key in categories:
            if cat_key in ANALYSIS_CATEGORIES:
                api_name_map.update(ANALYSIS_CATEGORIES[cat_key]["api_names"])

        # 配列 → 名前付きdict に変換
        named_results = {}
        for i, api_code in enumerate(target_apis):
            api_name = api_name_map.get(api_code, f"API{api_code}")
            if i < len(api_results_list):
                result = api_results_list[i]
                if result is None:
                    named_results[api_name] = {"status": "success", "feature_count": 0, "data": None}
                elif isinstance(result, dict) and "data" in result:
                    geojson = result["data"]
                    feature_count = len(geojson.get("features", [])) if isinstance(geojson, dict) else 0
                    named_results[api_name] = {
                        "status": "success",
                        "feature_count": feature_count,
                        "data": geojson,
                    }
                else:
                    named_results[api_name] = {"status": "success", "feature_count": 0, "data": result}
            else:
                named_results[api_name] = {"status": "error", "detail": "応答なし"}

        return {
            "input": data.get("input", {}),
            "api_results": named_results,
            "map_url": data.get("map_url", ""),
        }

    def fetch_category_data(
        self, lat: float, lon: float, categories: List[str]
    ) -> Dict[str, Any]:
        """
        指定カテゴリのデータをMCP経由で一括取得する。
        MCPの強み: 全APIを1回の呼び出しで取得、座標変換・フィルタリングはサーバー側で処理。
        """
        # 選択カテゴリのAPIコードを統合
        all_apis = []
        for cat_key in categories:
            if cat_key in ANALYSIS_CATEGORIES:
                all_apis.extend(ANALYSIS_CATEGORIES[cat_key]["apis"])

        all_apis = sorted(set(all_apis))

        if not all_apis:
            return {"error": "分析カテゴリが選択されていません"}

        # 別スレッドで非同期処理を実行（Streamlitのイベントループとの衝突を回避）
        result_container = [None]
        error_container = [None]

        def run_async():
            try:
                result_container[0] = asyncio.run(
                    self._call_mcp(lat, lon, all_apis)
                )
            except Exception as e:
                logger.error(f"MCP通信エラー: {e}", exc_info=True)
                error_container[0] = e

        thread = threading.Thread(target=run_async)
        thread.start()
        thread.join(timeout=120)

        if error_container[0]:
            return {"error": f"MCP通信エラー: {str(error_container[0])}"}

        if result_container[0] is None:
            return {"error": "MCP通信タイムアウト（120秒）"}

        # MCP応答を名前付きdictに変換して返す
        try:
            return self._transform_response(result_container[0], all_apis, categories)
        except Exception as e:
            logger.error(f"応答変換エラー: {e}", exc_info=True)
            logger.error(f"raw data type: {type(result_container[0])}, value: {str(result_container[0])[:500]}")
            return {"error": f"応答変換エラー: {str(e)}"}


def fetch_all_data(
    api_key: str,
    lat: float,
    lon: float,
    categories: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    MCPを使って不動産・ハザードデータを一括取得する。
    MCPの強み:
      - 25種のAPIを1回の呼び出しで統合取得
      - 座標→タイル変換をサーバー側で自動処理
      - ポリゴン重畳判定・距離フィルタリングをサーバー側で実行
    """
    if categories is None:
        categories = list(ANALYSIS_CATEGORIES.keys())

    client = MlitMcpClient(api_key)
    return client.fetch_category_data(lat, lon, categories)
