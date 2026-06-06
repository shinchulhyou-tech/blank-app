import streamlit as st
import anthropic
import re
import urllib.parse
import json
import os

st.set_page_config(
    page_title="AI 블로그 자동 생성기",
    page_icon="✍️",
    layout="wide"
)

st.markdown("""
<style>
.step-complete {
    background-color: #d4edda;
    border: 1px solid #c3e6cb;
    padding: 8px 16px;
    border-radius: 8px;
    text-align: center;
    color: #155724;
    font-weight: 500;
}
.step-active {
    background-color: #cce5ff;
    border: 2px solid #004085;
    padding: 8px 16px;
    border-radius: 8px;
    text-align: center;
    color: #004085;
    font-weight: bold;
}
.step-pending {
    background-color: #f8f9fa;
    border: 1px solid #dee2e6;
    padding: 8px 16px;
    border-radius: 8px;
    text-align: center;
    color: #6c757d;
}
.keyword-badge {
    display: inline-block;
    background-color: #e9ecef;
    border: 1px solid #ced4da;
    border-radius: 20px;
    padding: 4px 12px;
    margin: 3px;
    font-size: 0.875rem;
    color: #495057;
}
.main-keyword-badge {
    display: inline-block;
    background-color: #cce5ff;
    border: 1px solid #b8daff;
    border-radius: 20px;
    padding: 4px 12px;
    margin: 3px;
    font-size: 0.9rem;
    color: #004085;
    font-weight: 600;
}
</style>
""", unsafe_allow_html=True)

# ── Session state ──────────────────────────────────────────────────────────────
DEFAULTS = {
    'step': 1,
    'topic': '',
    'seo_data': None,
    'selected_title': '',
    'blog_content': '',
    'image_keywords': None,
    'html_content': '',
    'image1_url': '',
    'image2_url': '',
    'api_key': '',
}
for key, val in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = val


def get_client():
    api_key = st.session_state.api_key
    if not api_key:
        try:
            api_key = st.secrets["ANTHROPIC_API_KEY"]
        except Exception:
            api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        st.error("⚠️ Anthropic API 키가 필요합니다. 사이드바에서 API 키를 입력해주세요.")
        st.stop()
    return anthropic.Anthropic(api_key=api_key)


def extract_json(text: str) -> str:
    """Extract JSON from text, handling markdown code fences."""
    text = text.strip()
    match = re.search(r'```(?:json)?\s*([\s\S]+?)\s*```', text)
    if match:
        return match.group(1).strip()
    return text


def generate_seo_and_titles(topic: str) -> dict:
    client = get_client()
    prompt = f"""당신은 SEO 전문가입니다. 다음 주제에 대한 블로그 글을 위한 SEO 분석을 해주세요.

주제: {topic}

반드시 다음 JSON 형식으로만 응답하세요 (다른 텍스트 없이):
{{
    "main_keyword": "메인 키워드",
    "sub_keywords": ["서브키워드1", "서브키워드2", "서브키워드3", "서브키워드4", "서브키워드5"],
    "long_tail_keywords": ["롱테일키워드1", "롱테일키워드2", "롱테일키워드3"],
    "titles": [
        "제목1 (독자의 호기심을 자극하는 제목)",
        "제목2 (정보성이 강한 제목)",
        "제목3 (문제 해결형 제목)"
    ],
    "meta_description": "검색 결과에 표시될 150자 이내의 설명"
}}"""

    response = client.messages.create(
        model="claude-opus-4-8",
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}]
    )
    return json.loads(extract_json(response.content[0].text))


def generate_blog_post(title: str, topic: str, keywords: list, meta_description: str) -> str:
    client = get_client()
    kw_str = ", ".join(keywords)
    prompt = f"""당신은 네이버 블로그와 티스토리에서 10만 구독자를 보유한 인기 블로거입니다.
사람들이 공감하고 유용하다고 느끼는 자연스러운 글을 씁니다.

다음 정보를 바탕으로 블로그 글을 작성해주세요.

제목: {title}
주제: {topic}
포함할 키워드: {kw_str}
메타 설명: {meta_description}

작성 규칙:
1. 1800~2200자 내외로 작성
2. AI가 작성한 느낌이 나지 않도록 자연스럽고 인간적인 문체 사용
3. 직접 경험한 것처럼 1인칭으로 작성, 공감대를 형성하는 일상적 표현 사용
4. ## 소제목 3~4개 사용
5. 키워드를 자연스럽게 본문에 녹여서 사용
6. 반드시 글의 1/3 지점에 [IMAGE_1], 2/3 지점에 [IMAGE_2] 태그 삽입
7. 마지막 단락에 독자에게 도움이 되는 조언과 댓글 유도 문구 포함

제목은 제외하고 본문만 작성해주세요."""

    with client.messages.stream(
        model="claude-opus-4-8",
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}]
    ) as stream:
        return stream.get_final_message().content[0].text


def generate_image_keywords(topic: str, content: str) -> dict:
    client = get_client()
    prompt = f"""다음 블로그 주제와 내용에 어울리는 이미지를 찾기 위한 영문 검색 키워드 2개를 생성해주세요.

주제: {topic}
내용 앞부분: {content[:300]}

반드시 다음 JSON 형식으로만 응답하세요:
{{
    "image1_keyword": "영문 키워드1 (1~2 단어)",
    "image2_keyword": "영문 키워드2 (1~2 단어)"
}}"""

    response = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=150,
        messages=[{"role": "user", "content": prompt}]
    )
    return json.loads(extract_json(response.content[0].text))


def content_to_html(title: str, content: str, image1_url: str, image2_url: str,
                    meta_description: str, keywords: list) -> str:
    html = content

    # Convert headings
    html = re.sub(
        r'^## (.+)$',
        r'<h2 style="font-size:1.5em; font-weight:700; margin:32px 0 16px; '
        r'color:#1a1a1a; border-bottom:2px solid #f0f0f0; padding-bottom:8px;">\1</h2>',
        html, flags=re.MULTILINE
    )
    html = re.sub(
        r'^### (.+)$',
        r'<h3 style="font-size:1.2em; font-weight:600; margin:24px 0 12px; color:#333;">\1</h3>',
        html, flags=re.MULTILINE
    )

    # Bold text
    html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)

    img1 = (
        f'<figure style="margin:32px 0; text-align:center;">\n'
        f'  <img src="{image1_url}" alt="{title} 이미지 1" '
        f'style="max-width:100%; height:auto; border-radius:10px; '
        f'box-shadow:0 4px 12px rgba(0,0,0,0.1);">\n'
        f'  <figcaption style="margin-top:10px; color:#888; font-size:0.9em;">'
        f'{title}</figcaption>\n</figure>'
    )
    img2 = (
        f'<figure style="margin:32px 0; text-align:center;">\n'
        f'  <img src="{image2_url}" alt="{title} 이미지 2" '
        f'style="max-width:100%; height:auto; border-radius:10px; '
        f'box-shadow:0 4px 12px rgba(0,0,0,0.1);">\n'
        f'  <figcaption style="margin-top:10px; color:#888; font-size:0.9em;">'
        f'{title}</figcaption>\n</figure>'
    )

    html = html.replace('[IMAGE_1]', img1)
    html = html.replace('[IMAGE_2]', img2)

    # Convert paragraphs
    blocks = re.split(r'\n\n+', html)
    processed = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        if re.match(r'^<(h[23]|figure)', block):
            processed.append(block)
        else:
            block = block.replace('\n', '<br>\n')
            processed.append(
                f'<p style="margin:0 0 20px; line-height:1.9; color:#333;">{block}</p>'
            )

    body = '\n\n'.join(processed)
    kw_str = ', '.join(keywords)

    return f"""<!-- SEO 메타 정보 -->
<!-- 제목: {title} -->
<!-- 설명: {meta_description} -->
<!-- 키워드: {kw_str} -->

<div style="max-width:780px; margin:0 auto; font-family:'Noto Sans KR', 'Apple SD Gothic Neo', sans-serif; font-size:16px; line-height:1.8; color:#333; word-break:keep-all;">

<h1 style="font-size:2em; font-weight:700; margin:0 0 24px; color:#111; line-height:1.4;">{title}</h1>

{body}

</div>"""


# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ 설정")

    api_input = st.text_input(
        "Anthropic API Key",
        type="password",
        value=st.session_state.api_key,
        placeholder="sk-ant-...",
        help="anthropic.com에서 발급받은 API 키를 입력하세요"
    )
    if api_input:
        st.session_state.api_key = api_input

    st.divider()
    st.markdown("**사용 방법**")
    st.markdown("""
1. 📝 블로그 주제 입력
2. 🔍 SEO 키워드 & 제목 자동 생성
3. ✍️ AI가 블로그 글 작성
4. 👀 이미지 포함 미리보기 확인
5. 📋 HTML 복사 → 티스토리 붙여넣기
    """)

    st.divider()
    if st.button("🔄 처음부터 다시 시작", use_container_width=True):
        for key, val in DEFAULTS.items():
            if key != 'api_key':
                st.session_state[key] = val
        st.session_state.step = 1
        st.rerun()


# ── Header ─────────────────────────────────────────────────────────────────────
st.title("✍️ AI 블로그 자동 생성기")
st.caption("주제를 입력하면 SEO 최적화된 블로그 글과 이미지를 자동으로 생성합니다")

# Progress steps
step_names = ["주제 입력", "SEO & 제목", "글 생성", "미리보기", "HTML 변환"]
cols = st.columns(5)
for i, (col, name) in enumerate(zip(cols, step_names)):
    num = i + 1
    with col:
        if num < st.session_state.step:
            st.markdown(f'<div class="step-complete">✓ {name}</div>', unsafe_allow_html=True)
        elif num == st.session_state.step:
            st.markdown(f'<div class="step-active">● {name}</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="step-pending">○ {name}</div>', unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)


# ── Step 1: Topic Input ────────────────────────────────────────────────────────
if st.session_state.step == 1:
    st.subheader("📌 블로그 주제를 입력하세요")

    topic = st.text_input(
        "",
        value=st.session_state.topic,
        placeholder="예: 다이어트 식단 관리, 파이썬 독학 방법, 제주도 혼자 여행, 강아지 훈련 방법...",
        label_visibility="collapsed"
    )

    st.write("**예시 주제 (클릭하면 자동 입력):**")
    examples = ["다이어트 식단 관리", "파이썬 독학", "제주도 혼자 여행", "커피 홈카페", "주식 투자 입문"]
    ex_cols = st.columns(5)
    for i, ex in enumerate(examples):
        if ex_cols[i].button(ex, key=f"ex_{i}"):
            st.session_state.topic = ex
            st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)

    if st.button(
        "🔍 SEO 키워드 & 제목 생성하기",
        type="primary",
        disabled=not topic,
        use_container_width=True
    ):
        with st.spinner("🤖 SEO 키워드와 블로그 제목을 생성하고 있습니다..."):
            try:
                seo_data = generate_seo_and_titles(topic)
                st.session_state.topic = topic
                st.session_state.seo_data = seo_data
                st.session_state.step = 2
                st.rerun()
            except Exception as e:
                st.error(f"오류가 발생했습니다: {e}")


# ── Step 2: SEO & Title Selection ─────────────────────────────────────────────
elif st.session_state.step == 2:
    seo = st.session_state.seo_data
    st.subheader(f"🔍 SEO 분석 결과: '{st.session_state.topic}'")

    col1, col2 = st.columns([1, 1])
    with col1:
        st.markdown("**📊 메인 키워드**")
        st.markdown(
            f'<span class="main-keyword-badge">{seo["main_keyword"]}</span>',
            unsafe_allow_html=True
        )

        st.markdown("<br>**🏷️ 서브 키워드**", unsafe_allow_html=True)
        badges = " ".join(
            f'<span class="keyword-badge">{kw}</span>' for kw in seo["sub_keywords"]
        )
        st.markdown(badges, unsafe_allow_html=True)

        st.markdown("<br>**🔗 롱테일 키워드**", unsafe_allow_html=True)
        lt_badges = " ".join(
            f'<span class="keyword-badge">{kw}</span>' for kw in seo["long_tail_keywords"]
        )
        st.markdown(lt_badges, unsafe_allow_html=True)

    with col2:
        st.markdown("**📝 메타 설명 (검색 결과에 표시)**")
        st.info(seo["meta_description"])

    st.divider()
    st.subheader("🎯 블로그 제목 선택")
    st.caption("생성된 제목 중 하나를 선택하거나 직접 입력하세요.")

    options = seo["titles"] + ["✏️ 직접 입력"]
    selected = st.radio("", options, label_visibility="collapsed")

    final_title = ""
    if selected == "✏️ 직접 입력":
        final_title = st.text_input("제목을 직접 입력하세요:", placeholder="원하는 제목을 입력...")
    else:
        final_title = selected

    st.markdown("<br>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("← 이전", use_container_width=True):
            st.session_state.step = 1
            st.rerun()
    with c2:
        if st.button(
            "✍️ 블로그 글 생성하기",
            type="primary",
            disabled=not final_title,
            use_container_width=True
        ):
            st.session_state.selected_title = final_title
            with st.spinner("✍️ AI가 블로그 글을 작성하고 있습니다... (약 30~60초 소요)"):
                try:
                    all_kws = seo["sub_keywords"] + seo["long_tail_keywords"]
                    content = generate_blog_post(
                        final_title, st.session_state.topic, all_kws, seo["meta_description"]
                    )
                    img_kws = generate_image_keywords(st.session_state.topic, content)
                    st.session_state.blog_content = content
                    st.session_state.image_keywords = img_kws
                    st.session_state.step = 3
                    st.rerun()
                except Exception as e:
                    st.error(f"오류가 발생했습니다: {e}")


# ── Step 3: Preview ────────────────────────────────────────────────────────────
elif st.session_state.step == 3:
    img_kw = st.session_state.image_keywords
    kw1 = urllib.parse.quote(img_kw["image1_keyword"])
    kw2 = urllib.parse.quote(img_kw["image2_keyword"])
    image1_url = f"https://source.unsplash.com/800x400/?{kw1}"
    image2_url = f"https://source.unsplash.com/800x400/?{kw2}"
    st.session_state.image1_url = image1_url
    st.session_state.image2_url = image2_url

    st.subheader("👀 블로그 미리보기")
    st.caption("아래 내용을 확인 후 이상이 없으면 HTML로 변환하세요. 글이 마음에 들지 않으면 다시 생성할 수 있습니다.")

    # Render preview
    st.markdown(f"### {st.session_state.selected_title}")
    st.markdown("---")

    content = st.session_state.blog_content
    segments = re.split(r'\[IMAGE_[12]\]', content)
    image_tags = re.findall(r'\[IMAGE_[12]\]', content)
    images = [image1_url, image2_url]
    img_idx = 0

    for i, seg in enumerate(segments):
        if seg.strip():
            st.markdown(seg)
        if i < len(image_tags) and img_idx < len(images):
            st.image(images[img_idx], use_container_width=True)
            st.caption(f"이미지 {img_idx + 1}: {img_kw[f'image{img_idx + 1}_keyword']}")
            img_idx += 1

    st.divider()
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("← 이전", use_container_width=True):
            st.session_state.step = 2
            st.rerun()
    with c2:
        if st.button("🔄 글 다시 생성", use_container_width=True):
            with st.spinner("글을 다시 생성하고 있습니다..."):
                try:
                    seo = st.session_state.seo_data
                    all_kws = seo["sub_keywords"] + seo["long_tail_keywords"]
                    content = generate_blog_post(
                        st.session_state.selected_title,
                        st.session_state.topic,
                        all_kws,
                        seo["meta_description"]
                    )
                    img_kws = generate_image_keywords(st.session_state.topic, content)
                    st.session_state.blog_content = content
                    st.session_state.image_keywords = img_kws
                    st.rerun()
                except Exception as e:
                    st.error(f"오류: {e}")
    with c3:
        if st.button("✅ HTML 변환하기", type="primary", use_container_width=True):
            seo = st.session_state.seo_data
            all_kws = seo["sub_keywords"] + seo["long_tail_keywords"]
            html = content_to_html(
                st.session_state.selected_title,
                st.session_state.blog_content,
                image1_url,
                image2_url,
                seo["meta_description"],
                all_kws
            )
            st.session_state.html_content = html
            st.session_state.step = 4
            st.rerun()


# ── Step 4: HTML Export ────────────────────────────────────────────────────────
elif st.session_state.step == 4:
    st.subheader("📋 HTML 소스 코드")
    st.success("✅ 완성! 아래 HTML을 복사해서 티스토리 글쓰기의 HTML 모드에 붙여넣으세요.")

    with st.expander("📌 티스토리 붙여넣기 방법", expanded=True):
        st.markdown("""
1. [티스토리](https://tistory.com) 글쓰기 페이지로 이동
2. 에디터 상단 **'HTML'** 탭 클릭
3. 아래 HTML 코드 전체 선택 후 복사 (`Ctrl+A` → `Ctrl+C`)
4. 티스토리 HTML 에디터에 붙여넣기 (`Ctrl+V`)
5. **'기본'** 탭으로 돌아와 미리보기 확인 후 발행
        """)

    st.info(
        "💡 이미지는 Unsplash 무료 이미지로 자동 삽입됩니다. "
        "원하시면 직접 업로드한 이미지 URL로 교체하세요."
    )

    st.code(st.session_state.html_content, language="html")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("← 미리보기로 돌아가기", use_container_width=True):
            st.session_state.step = 3
            st.rerun()
    with col2:
        if st.button("🆕 새 블로그 글 작성", type="primary", use_container_width=True):
            for key, val in DEFAULTS.items():
                if key != 'api_key':
                    st.session_state[key] = val
            st.session_state.step = 1
            st.rerun()
