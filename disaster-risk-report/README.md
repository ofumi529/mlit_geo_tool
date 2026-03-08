# 中古マンション購入 総合分析レポートツール

国土交通省 **不動産情報ライブラリMCP**（25種API一括取得）と **Gemini AI** を組み合わせ、
中古マンション購入検討者向けに多角的な分析レポートを自動生成するツールです。

## 主な機能

### MCP経由で25種のAPIを一括取得
[mlit-geospatial-mcp](https://github.com/chirikuuka/mlit-geospatial-mcp) を使い、
座標変換・空間フィルタリングをサーバー側で自動処理。5つの分析カテゴリを選択可能：

| カテゴリ | 含まれるAPI | 概要 |
|---------|-----------|------|
| 災害リスク分析 | 災害危険区域、大規模盛土、地すべり、急傾斜地、液状化 | 地盤・災害リスクの有無と程度 |
| 都市計画・法規制 | 都市計画区域、用途地域、立地適正化、防火地域、地区計画、高度利用地区 | 建築制限と将来の街づくり方針 |
| 周辺施設・生活利便性 | 学校、保育園、医療機関、福祉施設、駅、図書館、公共施設 | 生活インフラの充実度 |
| 地価・不動産市場 | 不動産取引価格、地価公示・地価調査 | 周辺相場と価格トレンド |
| 人口動態・学区 | 小学校区、中学校区、将来推計人口 | 教育環境と人口の将来性 |

### Gemini AI 総合分析
- **総合スコア**（100点満点）＋ **カテゴリ別スコア**
- プロの不動産鑑定士目線の詳細レポート
- 中古マンション購入者向けの具体的アドバイス

### 地図UI
- 地図クリックで地点選択 or 住所検索（国土地理院API）
- 不動産情報ライブラリの地図表示URLリンク

## セットアップ

### 前提条件
- Python 3.10+
- Git

### 1. APIキーの取得
- **不動産情報ライブラリ APIキー**: [API利用申請ページ](https://www.reinfolib.mlit.go.jp/api/request/)
- **Gemini APIキー**: [Google AI Studio](https://aistudio.google.com/app/apikey)（有料プラン推奨: gemini-3.1-pro-preview を使用）

### 2. MCPサーバーのセットアップ
```bash
# リポジトリをclone（disaster-risk-report と同じ親ディレクトリに配置）
git clone https://github.com/chirikuuka/mlit-geospatial-mcp.git

# MCPサーバーの仮想環境を作成・依存関係インストール
cd mlit-geospatial-mcp
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

### 3. アプリの依存関係インストール
```bash
cd disaster-risk-report
pip install -r requirements.txt
```

### 4. 環境変数の設定
`.env` ファイルを編集：
```
MLIT_API_KEY=あなたの不動産情報ライブラリAPIキー
GEMINI_API_KEY=あなたのGemini_APIキー
```

### 5. アプリの起動
```bash
streamlit run app.py
```

## 使い方
1. ブラウザで http://localhost:8501 を開く
2. サイドバーで **分析カテゴリ** を選択（デフォルト: 災害リスク分析）
3. 地図をクリック or 住所検索で調査地点を選択
4. **「この地点を総合分析する」** ボタンをクリック
5. MCP経由でデータ取得 → Gemini AIが分析 → レポート表示

## ディレクトリ構成
```
260305_mlit_MCP_tool/
├── disaster-risk-report/     # 本アプリ
│   ├── app.py                # Streamlit UI
│   ├── mlit_client.py        # MCP通信クライアント
│   ├── gemini_analyzer.py    # Gemini AI分析
│   ├── .env                  # APIキー設定
│   └── requirements.txt
└── mlit-geospatial-mcp/      # MCPサーバー（git clone）
    └── src/server.py
```

## 技術スタック
- **UI**: Streamlit + Folium
- **データ取得**: mlit-geospatial-mcp（MCP Protocol / stdio通信）
- **AI分析**: Google Gemini 3.1 Pro Preview
- **ジオコーディング**: 国土地理院 住所検索API

## 注意事項
- 分析結果はAIによる参考情報です。実際の購入判断は専門家にご相談ください
- Gemini 3.1 Pro Preview は有料プランが必要です（無料プランでは利用不可）
- 不動産情報ライブラリのAPIキーは申請後に発行されます
- APIキーはサイドバーから手動入力することも可能です
