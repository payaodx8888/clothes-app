import streamlit as st
import pandas as pd
import gspread
from google.oauth2 import service_account
from google import genai
from PIL import Image
from pydantic import BaseModel
import io
import re
import datetime
import uuid
import time
import base64
import html
import hashlib

try:
    from streamlit_paste_button import paste_image_button
    HAS_PASTE_BTN = True
except Exception:
    HAS_PASTE_BTN = False

# ==========================================
# 設定・定数エリア
# ==========================================
_K1 = "AQ.Ab8RN6IHJDmDYNheq3LAZyIO"
_K2 = "qxY6KwNa5ouLQGFCnb7uLjxAlQ"
GEMINI_API_KEY = _K1 + _K2
try:
    if "GEMINI_API_KEY" in st.secrets:
        GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
except Exception:
    pass

SPREADSHEET_NAME = "洋服管理_DB"

CATEGORIES = [
    "トップス", "アウター", "ボトムス", "靴", "小物", "その他"
]
USAGE_TAGS = ["私服", "仕事", "ゴルフ", "運動"]
COLOR_GROUPS = [
    "黒系", "白系", "グレー系", "紺・青系",
    "茶・ベージュ系", "緑・カーキ系", "赤・暖色系", "その他"
]

EXPECTED_HEADERS = [
    "アイテムID", "ブランド", "アイテム名", "カテゴリ",
    "色", "表記サイズ", "着丈", "身幅", "肩幅", "袖丈",
    "ウエスト", "股下", "ヒップ", "わたり幅",
    "メイン画像URL", "サブ画像URL", "登録日", "メモ",
    "用途", "購入時期"
]

ALL_M_KEYS = [
    ("ウエスト", "W"),
    ("股下", "股下"),
    ("わたり幅", "わたり"),
    ("ヒップ", "H"),
    ("着丈", "着丈"),
    ("身幅", "身幅"),
    ("肩幅", "肩幅"),
    ("袖丈", "袖丈")
]

AUTO_MODEL_LABEL = "自動選択（推奨）"

st.set_page_config(
    page_title="WARDROBE",
    layout="wide",
    initial_sidebar_state="collapsed"
)

CUSTOM_CSS = """
<style>
.block-container {
    padding-top: 1.0rem !important;
    padding-bottom: 2rem !important;
    max-width: 940px !important;
}
.app-header {
    display: flex;
    align-items: baseline;
    gap: 10px;
    border-bottom: 1px solid rgba(128,128,128,0.25);
    padding-bottom: 6px;
    margin-bottom: 8px;
}
.app-title {
    font-size: 1.2rem;
    font-weight: 800;
    letter-spacing: 0.14em;
    margin: 0;
}
.app-sub {
    font-size: 0.68rem;
    opacity: 0.55;
    letter-spacing: 0.08em;
}
.stat-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    padding: 7px 10px;
    border-radius: 8px;
    background: rgba(128,128,128,0.08);
    margin: 6px 0 10px 0;
    font-size: 0.75rem;
}
.stat-total {
    font-weight: 800;
    font-size: 0.82rem;
    margin-right: 4px;
}
.stat-chip {
    padding: 2px 7px;
    border-radius: 99px;
    background: rgba(128,128,128,0.14);
    font-size: 0.7rem;
    font-weight: 600;
}
.spec-card {
    display: flex;
    gap: 12px;
    padding: 10px;
    border: 1px solid rgba(128,128,128,0.24);
    border-radius: 10px 10px 4px 4px;
    margin-bottom: 2px;
    background: rgba(128,128,128,0.03);
    align-items: center;
}
.spec-thumb {
    width: 68px;
    height: 68px;
    border-radius: 8px;
    object-fit: cover;
    flex-shrink: 0;
    background: rgba(128,128,128,0.1);
}
.spec-body {
    flex: 1;
    min-width: 0;
}
.spec-top {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
    margin-bottom: 3px;
}
.sz-badge {
    background: #111;
    color: #fff;
    font-size: 0.72rem;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 5px;
}
.tag-badge {
    background: rgba(37, 99, 235, 0.14);
    color: #3b82f6;
    font-size: 0.66rem;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 4px;
}
.date-txt {
    font-size: 0.68rem;
    opacity: 0.55;
    margin-left: auto;
}
.brand-txt {
    font-size: 0.78rem;
    font-weight: 700;
    opacity: 0.85;
}
.item-txt {
    font-size: 0.82rem;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 100%;
}
.color-txt {
    font-size: 0.72rem;
    opacity: 0.65;
}
.metrics-wrap {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-top: 4px;
}
.m-pill {
    font-size: 0.72rem;
    padding: 2px 6px;
    border-radius: 4px;
    background: rgba(128,128,128,0.12);
    font-weight: 500;
}
.m-pill b {
    font-weight: 700;
}
.memo-preview {
    margin-top: 5px;
    font-size: 0.72rem;
    opacity: 0.85;
    background: rgba(255, 193, 7, 0.12);
    border-left: 3px solid #f59e0b;
    padding: 3px 7px;
    border-radius: 3px;
    white-space: pre-wrap;
}
/* クローゼット用：スマホでも2列タイルを維持 */
div[data-testid="stHorizontalBlock"]:has(.closet-card) {
    display: grid !important;
    grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    gap: 10px !important;
    margin-bottom: 6px !important;
}
div[data-testid="stHorizontalBlock"]:has(.closet-card) > div {
    width: 100% !important;
    min-width: 0 !important;
    flex: unset !important;
}
.closet-card {
    border: 1px solid rgba(128,128,128,0.22);
    border-radius: 10px 10px 4px 4px;
    overflow: hidden;
    background: rgba(128,128,128,0.02);
    margin-bottom: 2px;
}
.closet-img-wrap {
    position: relative;
    width: 100%;
    aspect-ratio: 1 / 1;
    background: rgba(128,128,128,0.08);
}
.closet-img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
}
.closet-badge {
    position: absolute;
    top: 6px;
    left: 6px;
    background: rgba(0,0,0,0.75);
    color: #fff;
    font-size: 0.7rem;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 4px;
}
.closet-sub-cnt {
    position: absolute;
    bottom: 6px;
    right: 6px;
    background: rgba(0,0,0,0.65);
    color: #fff;
    font-size: 0.65rem;
    padding: 1px 6px;
    border-radius: 4px;
}
.closet-info {
    padding: 8px;
}
.closet-b {
    font-size: 0.7rem;
    font-weight: 700;
    opacity: 0.65;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.closet-n {
    font-size: 0.78rem;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-bottom: 3px;
}
.closet-m {
    font-size: 0.68rem;
    opacity: 0.75;
    line-height: 1.35;
}
.closet-memo {
    font-size: 0.68rem;
    opacity: 0.85;
    margin-top: 3px;
    padding-top: 3px;
    border-top: 1px dashed rgba(128,128,128,0.25);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
</style>
<div class="app-header">
  <p class="app-title">WARDROBE</p>
  <span class="app-sub">ARCHIVE & SIZING</span>
</div>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

class ClothInfo(BaseModel):
    brand: str = ""
    item_name: str = ""
    category: str = "トップス"
    color: str = ""
    detected_size_label: str = ""
    length: float = 0.0
    width: float = 0.0
    shoulder: float = 0.0
    sleeve: float = 0.0
    waist: float = 0.0
    inseam: float = 0.0
    hip: float = 0.0
    thigh: float = 0.0
    crop_image_index: int = 0
    crop_ymin: int = 0
    crop_xmin: int = 0
    crop_ymax: int = 1000
    crop_xmax: int = 1000

@st.cache_data(ttl=3600)
def get_available_models(api_key: str):
    fallback_defaults = [
        "gemini-flash-latest",
        "gemini-2.5-flash",
        "gemini-2.0-flash",
    ]
    try:
        client = genai.Client(api_key=api_key)
        fetched = []
        skip_words = (
            "tts", "image", "audio", "live", "embedding",
            "transcribe", "lyria", "robotics", "veo",
            "imagen", "computer-use", "nano-banana",
            "omni", "aqa", "bisheng"
        )
        for m in client.models.list():
            name = (getattr(m, "name", "") or "").replace("models/", "")
            actions = (
                getattr(m, "supported_actions", None)
                or getattr(m, "supported_generation_methods", None)
                or []
            )
            if actions and "generateContent" not in actions:
                continue
            low = name.lower()
            if (
                low.startswith("gemini-")
                and not any(w in low for w in skip_words)
            ):
                fetched.append(name)

        if not fetched:
            return fallback_defaults

        def model_rank(m_name: str):
            low = m_name.lower()
            is_flash_latest = 1 if low == "gemini-flash-latest" else 0
            is_flash = 1 if "flash" in low else 0
            is_lite = 1 if "lite" in low else 0
            is_exp = (
                1
                if any(x in low for x in ("exp", "preview", "thinking"))
                else 0
            )
            ver_m = re.search(r"gemini-(\d+(?:\.\d+)?)", low)
            ver = float(ver_m.group(1)) if ver_m else 0.0
            return (
                is_flash_latest,
                is_flash,
                -is_lite,
                -is_exp,
                ver,
                low,
            )

        return sorted(set(fetched), key=model_rank, reverse=True)
    except Exception:
        return fallback_defaults

def generate_with_fallback(
    client, contents, schema, selected: str, candidates: list
):
    if selected == AUTO_MODEL_LABEL or not selected:
        try_list = list(candidates)
    else:
        try_list = [selected] + [m for m in candidates if m != selected]

    last_err = None
    for model_name in try_list[:6]:
        for attempt in range(2):
            try:
                cfg = genai.types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                )
                res = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=cfg,
                )
                return res, model_name
            except Exception as err:
                last_err = err
                s = str(err).upper()
                if ("503" in s or "UNAVAILABLE" in s) and attempt == 0:
                    time.sleep(2)
                    continue
                if any(
                    k in s
                    for k in (
                        "404", "429", "NOT_FOUND",
                        "RESOURCE_EXHAUSTED", "DEPRECATED",
                        "NOT SUPPORTED", "503", "UNAVAILABLE"
                    )
                ):
                    break
                raise err
    raise last_err

def normalize_color_group(raw_color: str) -> str:
    s = str(raw_color or "").strip().upper()
    if not s:
        return "その他"
    if any(k in s for k in ["黒", "ブラック", "BLACK", "BLK", "墨"]):
        return "黒系"
    if any(k in s for k in [
        "白", "ホワイト", "WHITE", "WHT", "アイボリー",
        "オフホワイト", "キナリ", "生成"
    ]):
        return "白系"
    if any(k in s for k in [
        "グレー", "グレイ", "GRAY", "GREY", "チャコール",
        "シルバー", "杢"
    ]):
        return "グレー系"
    if any(k in s for k in [
        "紺", "ネイビー", "NAVY", "NVY", "青", "ブルー",
        "BLUE", "サックス", "インディゴ", "デニム", "水色"
    ]):
        return "紺・青系"
    if any(k in s for k in [
        "茶", "ブラウン", "BROWN", "ベージュ", "BEIGE",
        "キャメル", "モカ", "タン", "サンド", "チノ"
    ]):
        return "茶・ベージュ系"
    if any(k in s for k in [
        "緑", "グリーン", "GREEN", "カーキ", "KHAKI",
        "オリーブ", "OLIVE", "セージ", "ミント"
    ]):
        return "緑・カーキ系"
    if any(k in s for k in [
        "赤", "レッド", "RED", "ピンク", "PINK", "オレンジ",
        "ボルドー", "ワイン", "バーガンディ", "黄", "イエロー",
        "マスタード", "パープル", "紫"
    ]):
        return "赤・暖色系"
    return "その他"

def prepare_image_for_ai(img: Image.Image) -> Image.Image:
    w, h = img.size
    max_w, max_h = 1400, 3200
    ratio = min(max_w / w, max_h / h, 1.0)
    if ratio < 1.0:
        new_size = (int(w * ratio), int(h * ratio))
        return img.resize(
            new_size,
            Image.Resampling.LANCZOS
        )
    return img

def encode_img_for_sheet(
    pil_img: Image.Image, max_chars: int = 44000
) -> str:
    for dim in [550, 440, 340, 260, 200]:
        for q in [80, 68, 55, 45]:
            w, h = pil_img.size
            r = min(dim / w, dim / h, 1.0)
            resized = pil_img.resize(
                (int(w * r), int(h * r)),
                Image.Resampling.LANCZOS
            )
            buf = io.BytesIO()
            resized.save(buf, format="JPEG", quality=q)
            b64 = base64.b64encode(
                buf.getvalue()
            ).decode("utf-8")
            if len(b64) <= max_chars:
                return f"B64:{b64}"
    return ""

def decode_str_to_pil(val: str):
    s = str(val).strip()
    if s.startswith("B64:"):
        try:
            raw = base64.b64decode(s[4:])
            return Image.open(io.BytesIO(raw)).convert("RGB")
        except Exception:
            return None
    return None

def get_img_src(val: str) -> str:
    s = str(val).strip()
    if s.startswith("B64:"):
        return f"data:image/jpeg;base64,{s[4:]}"
    if s.startswith("http"):
        return s
    return ""

def show_saved_image(val: str, caption: str = ""):
    s = str(val).strip()
    if not s:
        return
    try:
        if s.startswith("B64:"):
            raw = base64.b64decode(s[4:])
            st.image(
                raw,
                caption=caption if caption else None,
                use_container_width=True
            )
        elif s.startswith("http"):
            st.image(
                s,
                caption=caption if caption else None,
                use_container_width=True
            )
    except Exception:
        pass

def fmt_num(v) -> str:
    try:
        f = float(v)
        if f <= 0:
            return ""
        return str(int(f)) if f.is_integer() else str(f)
    except Exception:
        return ""

def pack_images_for_row(img_list):
    if not img_list:
        return "", ""
    main_data = encode_img_for_sheet(
        img_list[0], max_chars=44000
    )
    sub_list = []
    sub_imgs = img_list[1:6]
    if sub_imgs:
        per_sub = int(43000 / len(sub_imgs))
        for s_img in sub_imgs:
            enc = encode_img_for_sheet(
                s_img, max_chars=per_sub
            )
            if enc:
                sub_list.append(enc)
    return main_data, ",".join(sub_list)

@st.cache_resource
def init_google_sheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    c_info = dict(st.secrets["gcp_service_account"])
    creds = (
        service_account.Credentials
        .from_service_account_info(c_info, scopes=scopes)
    )
    return gspread.authorize(creds)

try:
    gc = init_google_sheet()
    sh = gc.open(SPREADSHEET_NAME)
    worksheet = sh.sheet1
    current_headers = worksheet.row_values(1)
    if current_headers != EXPECTED_HEADERS:
        worksheet.update(
            range_name="A1:T1",
            values=[EXPECTED_HEADERS]
        )
except Exception as e:
    st.error(f"Google連携エラー: {e}")
    st.stop()

def save_memo_quickly(item_id: str, new_memo: str):
    id_col = worksheet.col_values(1)
    if item_id in id_col:
        row_num = id_col.index(item_id) + 1
        worksheet.update_cell(row_num, 18, new_memo)
        return True
    return False

if "staged_images" not in st.session_state:
    st.session_state.staged_images = []
if "dlg_staged_images" not in st.session_state:
    st.session_state.dlg_staged_images = []
if "processed_hashes_t3" not in st.session_state:
    st.session_state.processed_hashes_t3 = set()
if "processed_hashes_dlg" not in st.session_state:
    st.session_state.processed_hashes_dlg = set()
if "up_key_t3" not in st.session_state:
    st.session_state.up_key_t3 = 0
if "up_key_dlg" not in st.session_state:
    st.session_state.up_key_dlg = 0
if "last_ai_msg" not in st.session_state:
    st.session_state.last_ai_msg = ""

default_ym = datetime.date.today().strftime("%Y-%m")
default_form_values = {
    "f_brand": "",
    "f_item_name": "",
    "f_category": "トップス",
    "f_color": "",
    "f_size_label": "",
    "f_length": 0.0,
    "f_width": 0.0,
    "f_shoulder": 0.0,
    "f_sleeve": 0.0,
    "f_waist": 0.0,
    "f_inseam": 0.0,
    "f_hip": 0.0,
    "f_thigh": 0.0,
    "f_memo": "",
    "f_buy_date": default_ym
}
for k, v in default_form_values.items():
    if k not in st.session_state:
        st.session_state[k] = v

records = worksheet.get_all_records()
df = pd.DataFrame(records)
if not df.empty:
    for col_name in EXPECTED_HEADERS:
        if col_name not in df.columns:
            df[col_name] = ""
    df["色グループ"] = df["色"].apply(normalize_color_group)

# ==========================================
# 編集ポップアップ（モーダル）
# ==========================================
@st.dialog("✏️ アイテム編集・画像追加", width="large")
def open_edit_dialog(item_id: str):
    target_rows = df[df["アイテムID"].astype(str) == str(item_id)]
    if target_rows.empty:
        st.error("アイテムが見つかりません。")
        return
    sel_row = target_rows.iloc[0]

    existing_pils = []
    m_str = str(sel_row.get("メイン画像URL", "")).strip()
    if m_str:
        p_m = decode_str_to_pil(m_str)
        if p_m:
            existing_pils.append(p_m)
    s_str_all = str(sel_row.get("サブ画像URL", "")).strip()
    if s_str_all:
        for part in s_str_all.split(","):
            p_s = decode_str_to_pil(part)
            if p_s:
                existing_pils.append(p_s)

    kept_existing_pils = []
    if existing_pils:
        e_cols = st.columns(4)
        for idx, e_img in enumerate(existing_pils):
            with e_cols[idx % 4]:
                st.image(e_img, use_container_width=True)
                lbl = "メイン残す" if idx == 0 else f"サブ#{idx}"
                if st.checkbox(
                    lbl,
                    value=True,
                    key=f"dlg_keep_{item_id}_{idx}"
                ):
                    kept_existing_pils.append(e_img)

    dlg_files = st.file_uploader(
        "📁 画像を追加",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
        key=f"dlg_up_{st.session_state.up_key_dlg}"
    )
    if dlg_files:
        for df_f in dlg_files:
            raw_b = df_f.getvalue()
            h_v = hashlib.md5(raw_b).hexdigest()
            if h_v not in st.session_state.processed_hashes_dlg:
                st.session_state.processed_hashes_dlg.add(h_v)
                st.session_state.dlg_staged_images.append(
                    Image.open(io.BytesIO(raw_b)).convert("RGB")
                )

    db1, db2, db3 = st.columns([1.2, 1, 1.8])
    with db1:
        if HAS_PASTE_BTN:
            p_dlg = paste_image_button(
                label="📋 スクショ貼付",
                background_color="#2563eb",
                hover_background_color="#1d4ed8",
                key=f"dlg_paste_{st.session_state.up_key_dlg}"
            )
            if p_dlg.image_data is not None:
                b_io = io.BytesIO()
                p_dlg.image_data.save(b_io, format="PNG")
                h_p = hashlib.md5(b_io.getvalue()).hexdigest()
                if h_p not in st.session_state.processed_hashes_dlg:
                    st.session_state.processed_hashes_dlg.add(h_p)
                    st.session_state.dlg_staged_images.append(
                        p_dlg.image_data.convert("RGB")
                    )
    with db2:
        if st.button(
            "🗑️ 追加クリア",
            use_container_width=True,
            key=f"dlg_clr_{item_id}"
        ):
            st.session_state.dlg_staged_images = []
            st.session_state.processed_hashes_dlg = set()
            st.session_state.up_key_dlg += 1
            st.rerun()
    with db3:
        add_mode = st.radio(
            "追加位置",
            ["サブに追加", "メインに差替"],
            horizontal=True,
            label_visibility="collapsed",
            key=f"dlg_mode_{item_id}"
        )

    new_to_add = []
    if st.session_state.dlg_staged_images:
        n_cols = st.columns(4)
        for idx, n_img in enumerate(
            st.session_state.dlg_staged_images
        ):
            with n_cols[idx % 4]:
                st.image(n_img, use_container_width=True)
                if st.checkbox(
                    f"追加 #{idx+1}",
                    value=True,
                    key=f"dlg_add_chk_{item_id}_{idx}"
                ):
                    new_to_add.append(n_img)

    cur_usages = [
        u.strip()
        for u in str(sel_row.get("用途", "")).split(",")
        if u.strip()
    ]

    with st.form(f"dlg_form_{item_id}"):
        fc1, fc2, fc3 = st.columns([1.2, 1.5, 1])
        e_brand = fc1.text_input(
            "ブランド",
            value=str(sel_row.get("ブランド", ""))
        )
        e_name = fc2.text_input(
            "アイテム名",
            value=str(sel_row.get("アイテム名", ""))
        )
        e_buy = fc3.text_input(
            "購入時期",
            value=str(sel_row.get("購入時期", "")),
            placeholder="例: 2026-10"
        )

        fc4, fc5, fc6 = st.columns(3)
        cur_cat = str(sel_row.get("カテゴリ", "トップス"))
        cat_idx = (
            CATEGORIES.index(cur_cat)
            if cur_cat in CATEGORIES
            else 0
        )
        e_cat = fc4.selectbox(
            "カテゴリ", CATEGORIES, index=cat_idx
        )
        e_color = fc5.text_input(
            "色",
            value=str(sel_row.get("色", ""))
        )
        e_size = fc6.text_input(
            "サイズ",
            value=str(sel_row.get("表記サイズ", ""))
        )

        st.caption("用途タグ（複数選択可）")
        u_cols = st.columns(4)
        selected_usages = []
        for idx_u, u_name in enumerate(USAGE_TAGS):
            if u_cols[idx_u].checkbox(
                u_name,
                value=(u_name in cur_usages),
                key=f"dlg_u_{item_id}_{u_name}"
            ):
                selected_usages.append(u_name)

        sc1, sc2, sc3, sc4 = st.columns(4)
        e_len = sc1.number_input(
            "着丈",
            value=float(sel_row.get("着丈") or 0.0),
            step=0.5
        )
        e_wid = sc2.number_input(
            "身幅",
            value=float(sel_row.get("身幅") or 0.0),
            step=0.5
        )
        e_shd = sc3.number_input(
            "肩幅",
            value=float(sel_row.get("肩幅") or 0.0),
            step=0.5
        )
        e_slv = sc4.number_input(
            "袖丈",
            value=float(sel_row.get("袖丈") or 0.0),
            step
