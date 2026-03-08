import google.generativeai as genai
import json
from typing import Dict, Any, List


class ComprehensiveAnalyzer:
    """Gemini APIを使用して不動産総合データを分析し、レポートを生成するクラス"""

    def __init__(self, api_key: str):
        self.api_key = api_key
        genai.configure(api_key=self.api_key)
        # Gemini 3.1 Pro Preview
        self.model = genai.GenerativeModel("gemini-3.1-pro-preview")

    def analyze(
        self,
        mcp_data: Dict[str, Any],
        address: str,
        categories: List[str],
    ) -> Dict[str, Any]:
        """MCPから取得した全データを元に総合分析レポートを生成する"""

        if "error" in mcp_data:
            return {
                "score": 0,
                "category_scores": {},
                "report": f"データの取得に失敗しました。詳細: {mcp_data['error']}",
            }

        prompt = self._build_prompt(mcp_data, address, categories)

        try:
            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    response_mime_type="application/json",
                ),
            )

            result_json = json.loads(response.text)
            return {
                "score": result_json.get("score", 0),
                "category_scores": result_json.get("category_scores", {}),
                "report": result_json.get("report", "レポートの生成に失敗しました。"),
            }

        except Exception as e:
            return {
                "score": 0,
                "category_scores": {},
                "report": f"AIによる分析中にエラーが発生しました: {str(e)}",
            }

    def _build_prompt(
        self, mcp_data: Dict[str, Any], address: str, categories: List[str]
    ) -> str:
        data_str = json.dumps(mcp_data, ensure_ascii=False, indent=2)

        # カテゴリ説明テキストを動的に生成
        cat_descriptions = []
        if "disaster_risk" in categories:
            cat_descriptions.append(
                "■ 災害リスク分析: 災害危険区域(API16)、大規模盛土造成地マップ(API20)、"
                "地すべり防止地区(API21)、急傾斜地崩壊危険区域(API22)、液状化の発生傾向図(API25)"
            )
        if "urban_planning" in categories:
            cat_descriptions.append(
                "■ 都市計画・法規制: 都市計画区域・区域区分(API4)、用途地域(API5)、"
                "立地適正化計画区域(API6)、防火・準防火地域(API14)、地区計画(API23)、高度利用地区(API24)"
            )
        if "nearby_facilities" in categories:
            cat_descriptions.append(
                "■ 周辺施設・生活利便性: 学校(API9)、保育園・幼稚園等(API10)、"
                "医療機関(API11)、福祉施設(API12)、駅別乗降客数(API15)、図書館(API17)、"
                "市区町村役場・集会施設等(API18)"
            )
        if "land_price" in categories:
            cat_descriptions.append(
                "■ 地価・不動産市場: 不動産取引価格情報(API1)、地価公示・地価調査(API3)"
            )
        if "population_school" in categories:
            cat_descriptions.append(
                "■ 人口動態・学区: 小学校区(API7)、中学校区(API8)、将来推計人口250mメッシュ(API13)"
            )

        category_text = "\n".join(cat_descriptions)

        prompt = f"""あなたは経験豊富で公平な「プロの不動産鑑定士兼防災コンサルタント」です。
中古マンション購入を検討している一般のお客様に対して、対象地点を多角的に評価し、
分かりやすく解説する総合レポートを作成してください。

【対象地点】
{address}

【国土交通省 不動産情報ライブラリMCPから取得したデータ（JSON形式）】
{data_str}

【分析対象カテゴリ】
{category_text}

【指示】
上記のデータを詳細に分析し、以下のJSON形式で結果を出力してください。

{{
  "score": [0から100までの整数。総合的な「住みやすさ＆安全性スコア」。100が最高],
  "category_scores": {{
    "disaster_risk": [0-100, 災害リスクの安全度。分析対象でなければ省略],
    "urban_planning": [0-100, 都市計画の利便度。分析対象でなければ省略],
    "nearby_facilities": [0-100, 周辺施設の充実度。分析対象でなければ省略],
    "land_price": [0-100, 地価の適正度・将来性。分析対象でなければ省略],
    "population_school": [0-100, 人口・教育環境の充実度。分析対象でなければ省略]
  }},
  "report": "[Markdown形式の総合分析レポート]"
}}

【レポート（reportフィールド）に含めるべき内容】

1. **総合評価サマリ**（3〜5行で結論を簡潔に）

2. **カテゴリ別の詳細分析**（分析対象カテゴリごとにセクションを分けて記述）
   - 災害リスク分析: 各災害データの有無と具体的なリスク程度
   - 都市計画・法規制: 用途地域・防火地域等の建築制限とその影響
   - 周辺施設・生活利便性: 学校・病院・駅などの充実度と距離感
   - 地価・不動産市場: 周辺相場と価格トレンド
   - 人口動態・学区: 将来人口推計と学区の評価

3. **中古マンション購入者へのプロのアドバイス**
   - この地点でマンションを買う場合の具体的な注意点
   - 追加で確認すべき事項（現地調査、管理組合、修繕計画など）
   - 価格交渉に使える情報

【トーン＆マナー】
- 専門用語を並べるだけでなく、「つまりどういうことか」を噛み砕いて説明
- 危険な場合はしっかり警鐘を鳴らし、安全な場合は安心感を与えつつ油断しないアドバイス
- お客様の不安（ペイン）に寄り添う温かみのある、しかしプロとして客観的なトーン
- データが0件（該当なし）の項目は「リスクなし」として正しく評価する
- GeoJSONのfeatures配列が空やnullの場合はそのエリアに該当するリスク区域がないことを意味する
"""
        return prompt


def analyze_comprehensive(
    api_key: str,
    mcp_data: Dict[str, Any],
    address: str,
    categories: List[str],
) -> Dict[str, Any]:
    """MCPデータの総合分析を行うラッパー関数"""
    analyzer = ComprehensiveAnalyzer(api_key)
    return analyzer.analyze(mcp_data, address, categories)
