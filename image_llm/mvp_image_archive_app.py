
# -*- coding: utf-8 -*-
import os
import json
import glob
from pathlib import Path
from collections import Counter, defaultdict
from typing import Dict, List, Tuple, Optional

import streamlit as st
from PIL import Image

# ------------------------------
# Page config
# ------------------------------
st.set_page_config(
    page_title="이미지 아카이브 분석(MVP)",
    page_icon="🖼️",
    layout="wide",
)

# ------------------------------
# Small CSS helpers (oval chips etc.)
# ------------------------------
CHIP_CSS = """
<style>
.chips-row {
  display: flex;
  flex-wrap: wrap;
  gap: .5rem .5rem;
  margin: .25rem 0 1rem;
}
.chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: .35rem .75rem;
  border-radius: 999px;
  border: 1px solid rgba(0,0,0);
  background: rgba(255,255,255);
  font-size: 0.9rem;
  line-height: 1;
  white-space: nowrap;
}
.chip-strong {
  background: rgba(99,102,241,.10);
  border-color: rgba(99,102,241,.25);
}
hr.sep { border: none; border-top: 1px solid rgba(0,0,0,.08); margin: 1.5rem 0; }
img.thumb { border-radius: 8px; }
.card {
  border: 1px solid rgba(0,0,0,.08);
  border-radius: 12px;
  padding: .75rem .9rem;
  background: white;
  box-shadow: 0 1px 2px rgba(0,0,0,.04);
}
</style>
"""
st.markdown(CHIP_CSS, unsafe_allow_html=True)

SIDEBAR_CSS = """
<style>
/* Sidebar polish */
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #ffffff 0%, #f7f7fb 100%);
  border-right: 1px solid rgba(0,0,0,.06);
}
[data-testid="stSidebar"] .block-container {
  padding-top: .75rem;
  padding-bottom: 1rem;
}
[data-testid="stSidebar"] h1, 
[data-testid="stSidebar"] h2, 
[data-testid="stSidebar"] h3 {
  margin-top: .25rem;
}
.sidebar-section-title {
  font-weight: 700;
  font-size: 0.95rem;
  letter-spacing: .2px;
  margin: .5rem 0 .25rem;
  opacity: .9;
}
.sidebar-hr { border: none; border-top: 1px solid rgba(0,0,0,.08); margin: .75rem 0; }
</style>
"""
st.markdown(SIDEBAR_CSS, unsafe_allow_html=True)


# ------------------------------
# Paths & discovery
# ------------------------------
SCRIPT_DIR = Path(__file__).parent.resolve()
CANDIDATE_RESULTS = [
    SCRIPT_DIR / "all_results.json",
    SCRIPT_DIR / "results" / "all_results.json",
    SCRIPT_DIR / "data" / "all_results.json",
    Path("/mnt/data/all_results.json"),
]

def find_all_results_json() -> Optional[Path]:
    for p in CANDIDATE_RESULTS:
        if p.exists():
            return p
    return None

def find_data_archives() -> List[Path]:
    # An "archive" is any directory inside a data/ folder that contains images
    candidates = []
    for root in [SCRIPT_DIR / "data", Path("/mnt/data/data")]:
        if root.exists():
            for d in sorted([p for p in root.iterdir() if p.is_dir()]):
                candidates.append(d)
    return candidates

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")

def list_images_in_archive(archive_dir: Path) -> List[Path]:
    files = []
    for ext in IMAGE_EXTS:
        files.extend(sorted(archive_dir.glob(f"*{ext}")))
    return files

def best_image_path_for_name(archive_dir: Path, base_name: str) -> Optional[Path]:
    """
    Try to find an image file inside archive_dir that matches the base_name (without extension).
    Accepts partial startswith match for convenience.
    """
    # direct exact (case-insensitive) match first
    for ext in IMAGE_EXTS:
        p = archive_dir / f"{base_name}{ext}"
        if p.exists():
            return p
        # case-insensitive try
        for f in archive_dir.glob(f"*{ext}"):
            if f.stem.lower() == base_name.lower():
                return f
    # startswith fallback
    lowered = base_name.lower()
    for ext in IMAGE_EXTS:
        for f in archive_dir.glob(f"*{ext}"):
            if f.stem.lower().startswith(lowered):
                return f
    return None

# ------------------------------
# Data loading
# ------------------------------
@st.cache_data(show_spinner=False)
def load_results() -> Tuple[Optional[Dict], Optional[str]]:
    path = find_all_results_json()
    if not path:
        return None, None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Archive keys at the top level (e.g., "olympic_posters")
        archive_keys = list(data.keys())
        return data, archive_keys[0] if archive_keys else None
    except Exception as e:
        st.exception(e)
        return None, None

def aggregate_top_keywords(images_dict: Dict[str, dict], limit: int = 50, summary_key: str = "aesthetic_summary") -> List[Tuple[str, int]]:
    counter = Counter()
    for img_name, payload in images_dict.items():
        kw = (payload or {}).get(summary_key, {}).get("keyword", {})
        # Expecting dict: {line: [...], shape: [...], ...}
        for arr in kw.values():
            if isinstance(arr, list):
                counter.update([w for w in arr if isinstance(w, str)])
    return counter.most_common(limit)

# ------------------------------
# Sidebar: archive & page selection
# ------------------------------
st.sidebar.title("📁 설정")
st.sidebar.markdown('<div class="sidebar-section-title">🗂 아카이브 선택</div>', unsafe_allow_html=True)
archives = find_data_archives()
archive_names = [a.name for a in archives]
if not archives:
    st.sidebar.info("`data/` 폴더(또는 `/mnt/data/data`) 안에 이미지 아카이브 폴더를 넣어주세요.")
selected_archive_name = st.sidebar.selectbox("이미지 아카이브 선택", options=archive_names or ["(없음)"])
selected_archive_dir = next((a for a in archives if a.name == selected_archive_name), None)

st.sidebar.markdown('<hr class="sidebar-hr" />', unsafe_allow_html=True)
st.sidebar.markdown('<div class="sidebar-section-title">🧭 페이지</div>', unsafe_allow_html=True)
page = st.sidebar.radio("페이지", ["이미지 아카이브 정보", "7 Element of Art", "Visual Description", "13 Principle of Graphic Desgin"], index=0)

# Load results json once
results_json, default_archive_key = load_results()
available_archive_keys = list(results_json.keys()) if results_json else []
st.sidebar.markdown('<hr class="sidebar-hr" />', unsafe_allow_html=True)
st.sidebar.markdown('<div class="sidebar-section-title">📊 결과 JSON 키</div>', unsafe_allow_html=True)
selected_results_key = st.sidebar.selectbox(
    "results의 아카이브 키 선택",
    options=available_archive_keys or ["(없음)"],
    index=available_archive_keys.index(default_archive_key) if results_json and default_archive_key in available_archive_keys else 0,
)

st.sidebar.caption("💡 `all_results.json`은 자동 탐색합니다. 위치: `script/`, `results/`, `data/`, 또는 `/mnt/data/`.")

# ------------------------------
# Page 1: 이미지 아카이브 선택
# ------------------------------
if page == "이미지 아카이브 정보":
    st.title("🖼️ 이미지 아카이브 정보")
    if not selected_archive_dir or selected_archive_name == "(없음)":
        st.warning("좌측에서 아카이브 폴더를 선택해주세요.")
        st.stop()

    imgs = list_images_in_archive(selected_archive_dir)
    st.subheader(f"선택한 폴더: `{selected_archive_name}`")
    st.write(f"이 폴더에는 **{len(imgs)}**개의 이미지 파일이 존재합니다.")
    st.divider()

    if not imgs:
        st.info("이미지 파일이 없습니다. PNG/JPG/WEBP 파일을 추가해주세요.")
    else:
        # Gallery
        cols = st.columns(4, gap="small")
        for i, p in enumerate(imgs):
            with cols[i % 4]:
                try:
                    st.image(str(p), use_container_width=True)
                except Exception:
                    st.write(p.name)

# ------------------------------
# Page 2: 미적 7대 요소 분석
# ------------------------------

elif page == "7 Element of Art":
    st.title("🎨 7 Element of Art")

    if not results_json:
        st.error("`all_results.json`을 찾을 수 없습니다. `results/` 또는 `/mnt/data/`에 파일을 배치해주세요.")
        st.stop()

    if selected_results_key not in results_json:
        st.error(f"`{selected_results_key}` 키를 results에서 찾을 수 없습니다.")
        st.stop()

    archive_payload = results_json[selected_results_key]
    images_dict = archive_payload.get("images", {})
    group_keywords = (archive_payload.get("group_keywords") or {}).get("aesthetic_summary")

    # 상단 타이틀(이미지 아카이브 제목)
    st.header(selected_results_key.replace("_", " "))

    # 아카이브 내 전체 이미지 미적 키워드 50개 (제목 바로 아래로 이동)
    topk = aggregate_top_keywords(images_dict, limit=10000, summary_key="aesthetic_summary")
    st.subheader(f"아카이브 내 빈도 높은 키워드 (상위 {len(topk)})")
    if topk:
        st.markdown('<div class="chips-row">' +
                    "".join([f'<span class="chip">{cnt} {w}</span>' for w, cnt in topk]) +
                    '</div>', unsafe_allow_html=True)
    else:
        st.caption("키워드를 집계할 수 없습니다.")

    st.markdown('<hr class="sep" />', unsafe_allow_html=True)

    # 5개 키워드 그룹 - 탭으로 전환 (그룹 제목을 클릭하면 내용 표시, 기본은 첫 번째 그룹)
    if group_keywords:
        st.subheader("키워드 그룹 (5)")
        group_names = list(group_keywords.keys())

        # 탭 생성: 기본 선택은 첫 번째 탭
        tabs = st.tabs(group_names)
        for idx, gname in enumerate(group_names):
            gpayload = group_keywords.get(gname, {})
            with tabs[idx]:
                st.subheader(gname)

                # 핵심 키워드
                kw_dict = gpayload.get("keywords") or {}
                core_keywords = list(kw_dict.keys())
                if core_keywords:
                    st.markdown("**핵심 키워드**")
                    st.markdown('<div class="chips-row">' + "".join([f'<span class="chip">{w}</span>' for w in core_keywords]) + '</div>', unsafe_allow_html=True)

                # 그룹 이미지 갤러리
                group_imgs = gpayload.get("images") or []
                if selected_archive_dir is None:
                    st.info("좌측에서 아카이브 폴더를 선택하면 이미지 썸네일을 표시합니다.")
                elif group_imgs:
                    cols = st.columns(4, gap="small")
                    for i, base in enumerate(group_imgs):
                        img_path = best_image_path_for_name(selected_archive_dir, base)
                        with cols[i % 4]:
                            if img_path and img_path.exists():
                                try:
                                    st.image(str(img_path), use_container_width=True)
                                except Exception:
                                    st.write(base)
                            else:
                                st.caption(f"{base} (이미지 미발견)")
                else:
                    st.caption("이 그룹에 연결된 이미지가 없습니다.")
    else:
        st.info("`group_keywords.aesthetic_summary`가 없습니다.")


elif page == "Visual Description":
    st.title("🧩 Visual Description")

    if not results_json:
        st.error("`all_results.json`을 찾을 수 없습니다. `results/` 또는 `/mnt/data/`에 파일을 배치해주세요.")
        st.stop()

    if selected_results_key not in results_json:
        st.error(f"`{selected_results_key}` 키를 results에서 찾을 수 없습니다.")
        st.stop()

    archive_payload = results_json[selected_results_key]
    images_dict = archive_payload.get("images", {})
    group_keywords = (archive_payload.get("group_keywords") or {}).get("graphic_design_summary")

    # 상단 타이틀(이미지 아카이브 제목)
    st.header(selected_results_key.replace("_", " "))

    # 아카이브 내 전체 이미지 키워드 50개 (제목 바로 아래)
    topk = aggregate_top_keywords(images_dict, limit=10000, summary_key="graphic_design_summary")
    st.subheader(f"아카이브 내 빈도 높은 키워드 (상위 {len(topk)})")
    if topk:
        st.markdown('<div class="chips-row">' +
                    "".join([f'<span class="chip">{cnt} {w}</span>' for w, cnt in topk]) +
                    '</div>', unsafe_allow_html=True)
    else:
        st.caption("키워드를 집계할 수 없습니다.")

    st.markdown('<hr class="sep" />', unsafe_allow_html=True)

    # 5개 키워드 그룹 - 탭
    if group_keywords:
        st.subheader("키워드 그룹 (5)")
        group_names = list(group_keywords.keys())
        tabs = st.tabs(group_names)
        for idx, gname in enumerate(group_names):
            gpayload = group_keywords.get(gname, {})
            with tabs[idx]:
                st.subheader(gname)

                # 핵심 키워드
                kw_dict = gpayload.get("keywords") or {}
                core_keywords = list(kw_dict.keys())
                if core_keywords:
                    st.markdown("**핵심 키워드**")
                    st.markdown('<div class="chips-row">' + "".join([f'<span class="chip">{w}</span>' for w in core_keywords]) + '</div>', unsafe_allow_html=True)

                # 그룹 이미지 갤러리
                group_imgs = gpayload.get("images") or []
                if selected_archive_dir is None:
                    st.info("좌측에서 아카이브 폴더를 선택하면 이미지 썸네일을 표시합니다.")
                elif group_imgs:
                    cols = st.columns(4, gap="small")
                    for i, base in enumerate(group_imgs):
                        img_path = best_image_path_for_name(selected_archive_dir, base)
                        with cols[i % 4]:
                            if img_path and img_path.exists():
                                try:
                                    st.image(str(img_path), use_container_width=True)
                                except Exception:
                                    st.write(base)
                            else:
                                st.caption(f"{base} (이미지 미발견)")
                else:
                    st.caption("이 그룹에 연결된 이미지가 없습니다.")
    else:
        st.info("`group_keywords.graphic_design_summary`가 없습니다.")


elif page == "13 Principle of Graphic Desgin":
    st.title("📐 13 Principle of Graphic Desgin")

    if not results_json:
        st.error("`all_results.json`을 찾을 수 없습니다. `results/` 또는 `/mnt/data/`에 파일을 배치해주세요.")
        st.stop()

    if selected_results_key not in results_json:
        st.error(f"`{selected_results_key}` 키를 results에서 찾을 수 없습니다.")
        st.stop()

    archive_payload = results_json[selected_results_key]
    images_dict = archive_payload.get("images", {})
    group_keywords = (archive_payload.get("group_keywords") or {}).get("graphic_principle_summary")

    # 상단 타이틀(이미지 아카이브 제목)
    st.header(selected_results_key.replace("_", " "))

    # 아카이브 내 전체 이미지 키워드 50개 (제목 바로 아래)
    topk = aggregate_top_keywords(images_dict, limit=10000, summary_key="graphic_principle_summary")
    st.subheader(f"아카이브 내 빈도 높은 키워드 (상위 {len(topk)})")
    if topk:
        st.markdown('<div class="chips-row">' +
                    "".join([f'<span class="chip">{cnt} {w}</span>' for w, cnt in topk]) +
                    '</div>', unsafe_allow_html=True)
    else:
        st.caption("키워드를 집계할 수 없습니다.")

    st.markdown('<hr class="sep" />', unsafe_allow_html=True)

    # 5개 키워드 그룹 - 탭
    if group_keywords:
        st.subheader("키워드 그룹 (5)")
        group_names = list(group_keywords.keys())
        tabs = st.tabs(group_names)
        for idx, gname in enumerate(group_names):
            gpayload = group_keywords.get(gname, {})
            with tabs[idx]:
                st.subheader(gname)

                # 핵심 키워드
                kw_dict = gpayload.get("keywords") or {}
                core_keywords = list(kw_dict.keys())
                if core_keywords:
                    st.markdown("**핵심 키워드**")
                    st.markdown('<div class="chips-row">' + "".join([f'<span class="chip">{w}</span>' for w in core_keywords]) + '</div>', unsafe_allow_html=True)

                # 그룹 이미지 갤러리
                group_imgs = gpayload.get("images") or []
                if selected_archive_dir is None:
                    st.info("좌측에서 아카이브 폴더를 선택하면 이미지 썸네일을 표시합니다.")
                elif group_imgs:
                    cols = st.columns(4, gap="small")
                    for i, base in enumerate(group_imgs):
                        img_path = best_image_path_for_name(selected_archive_dir, base)
                        with cols[i % 4]:
                            if img_path and img_path.exists():
                                try:
                                    st.image(str(img_path), use_container_width=True)
                                except Exception:
                                    st.write(base)
                            else:
                                st.caption(f"{base} (이미지 미발견)")
                else:
                    st.caption("이 그룹에 연결된 이미지가 없습니다.")
    else:
        st.info("`group_keywords.graphic_principle_summary`가 없습니다.")
