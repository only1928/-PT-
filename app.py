import streamlit as st
from openai import OpenAI
import re
import os
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from io import BytesIO
import plotly.graph_objects as go

model_name = "gpt-4o-mini"

# OpenAI API 키 로드 (환경변수 또는 Streamlit secrets 사용)
api_key = os.getenv("OPENAI_API_KEY") or st.secrets.get("OPENAI_API_KEY", None)
if not api_key:
    st.error("OPENAI_API_KEY 환경변수를 설정해주세요. (.env 파일 또는 .streamlit/secrets.toml)")
    st.stop()

client = OpenAI(api_key=api_key)

# -------------------------
# 페이지 설정
# -------------------------

st.set_page_config(
    page_title="불타는 PT코치",
    page_icon="🔥",
    layout="wide"
)

# -------------------------
# HERO UI
# -------------------------

st.markdown(
"""
<h1 style='text-align:center;'>🔥 불타는 PT코치 🔥</h1>
<h4 style='text-align:center;'>AI가 말아주는 맞춤 운동 루틴🔥 아 맛있다!</h4>
<hr>
""",
unsafe_allow_html=True
)

# -------------------------
# PDF 폰트
# -------------------------

pdfmetrics.registerFont(
    TTFont("Nanum", "C:/Windows/Fonts/malgun.ttf")
)

# -------------------------
# BMI 계산
# -------------------------

def calculate_bmi(height, weight):
    height_m = height / 100
    bmi = weight / (height_m ** 2)
    return round(bmi, 2)

def bmi_category(bmi):

    if bmi < 18.5:
        return "저체중"
    elif 18.5 <= bmi < 23:
        return "정상"
    elif 23 <= bmi < 25:
        return "과체중"
    elif 25 <= bmi < 30:
        return "비만"
    else:
        return "고도비만"

# -------------------------
# ⭐ 체형 자동 분석
# -------------------------

def analyze_body_type(bmi, body_fat, muscle):

    # 마른 체형
    if bmi < 18.5:
        return "마른 체형"

    # 정상 BMI 구간
    elif bmi < 23:

        if body_fat >= 25 and muscle < 30:
            return "마른 비만"

        elif muscle >= 35 and body_fat < 18:
            return "근육형"

        else:
            return "균형 체형"

    # 과체중 구간
    elif bmi < 25:

        if muscle >= 35 and body_fat < 20:
            return "근육형"

        elif body_fat >= 22:
            return "체지방형"

        else:
            return "균형 체형"

    # 비만 구간
    else:

        if body_fat >= 30:
            return "비만 체형"

        elif muscle >= 35:
            return "근육형"

        else:
            return "체지방형"

# -------------------------
# ⭐ 체형 기반 체지방률 추정
# -------------------------

def estimate_body_fat_from_type(body_type):  # ⭐ 추가

    mapping = {

        "🦴 마른 체형": 12,
        "🙂 보통 체형": 18,
        "💪 근육형": 14,
        "🍔 체지방형": 24,
        "🐷 비만": 30

    }

    return mapping[body_type]

def determine_intensity(category):

    intensity_map = {

        "저체중": "가볍게",
        "정상": "적당",
        "과체중": "고강도",
        "비만": "고강도",
        "고도비만": "가볍게"

    }

    return intensity_map[category]

def calorie_guide(category):

    calorie_map = {

        "저체중": "2200 ~ 2500 kcal",
        "정상": "2000 ~ 2200 kcal",
        "과체중": "1800 ~ 2000 kcal",
        "비만": "1500 ~ 1800 kcal",
        "고도비만": "1400 ~ 1600 kcal"

    }

    return calorie_map[category]

# -------------------------
# PDF 생성
# -------------------------

def create_pdf(text):

    buffer = BytesIO()

    pdf = canvas.Canvas(buffer)
    pdf.setFont("Nanum", 12)

    y = 750

    for line in text.split("\n"):

        pdf.drawString(50, y, line)
        y -= 20

        if y < 50:
            pdf.showPage()
            pdf.setFont("Nanum", 12)
            y = 750

    pdf.save()

    buffer.seek(0)

    return buffer

# -------------------------
# session_state
# -------------------------

for key in [
    "bmi_done",
    "routine_done",
    "routine_result",
    "messages",
    "gender",
    "bmi",
    "category",
    "intensity",
    "calories",
    "experience",
    "body_fat",     # ⭐ 추가
    "muscle",     # ⭐ 추가
    "know_body",   # ⭐ 추가
    "body_analysis"   # ⭐ 추가
]:
    if key not in st.session_state:
        st.session_state[key] = None

st.session_state.bmi_done = st.session_state.bmi_done or False
st.session_state.routine_done = st.session_state.routine_done or False

if st.session_state.messages is None:
    st.session_state.messages = []

# -------------------------
# 사이드바
# -------------------------

with st.sidebar:

    st.header("👤 내 정보")
    
    st.markdown("### 📊 BMI 기준")

    st.markdown(
    """
    🟦 저체중 (<18.5)  
    🟩 정상 (18.5 ~ 23)  
    🟨 과체중 (23 ~ 25)  
    🟥 비만 (25 ~ 30)  
    🟪 고도비만 (30 이상)  
    """
    )

    st.divider()
    
    # 성별
    if st.session_state.gender:
        st.write("성별:", st.session_state.gender)

    # BMI + 색상
    if st.session_state.bmi:

        category = st.session_state.category

        if category == "저체중":
            icon = "🔵"
        elif category == "정상":
            icon = "🟢"
        elif category == "과체중":
            icon = "🟡"
        else:
            icon = "🔴"

        st.write(f"BMI: {st.session_state.bmi} {icon}")

    # 체형
    if st.session_state.category:
        st.write("BMI기준 결과 체형:", st.session_state.category)

    st.divider()

    # 운동 경험
    if st.session_state.experience:
        st.subheader("🏋 운동 경험")
        st.write(st.session_state.experience)

    # 운동 강도
    if st.session_state.intensity:
        st.subheader("🔥 추천 운동 강도")
        st.write(st.session_state.intensity)

    # 칼로리
    if st.session_state.calories:
        st.subheader("🍽 권장 칼로리")
        st.write(st.session_state.calories)

    # 추천 운동 빈도
    if st.session_state.category:

        category = st.session_state.category

        if category == "저체중":
            freq = "주 3 ~ 4회"
        elif category == "정상":
            freq = "주 3 ~ 5회"
        elif category == "과체중":
            freq = "주 4 ~ 5회"
        else:
            freq = "주 3 ~ 4회"

        st.subheader("📅 추천 운동 빈도")
        st.write(freq)

# -------------------------
# Step1
# -------------------------

st.header("1️⃣ 신체 정보 입력")

col1, col2 = st.columns(2)

with col1:
    height = st.number_input("키 (cm)", min_value=120, max_value=220)

with col2:
    weight = st.number_input("몸무게 (kg)", min_value=30, max_value=200)

gender = st.selectbox("성별", ["남성", "여성"])

experience = st.selectbox(
    "운동 경험",
    ["운동 초보", "운동 경험 있음"]
)

# ⭐ 추가 (체성분 입력 방식 선택)

st.subheader("📊 체성분 정보")

know_body = st.radio(
    "체지방률과 근육량을 알고 있나요?",
    ["알고 있음", "모름"]
)

# ⭐ 알고 있는 경우

if know_body == "알고 있음":

    body_fat = st.number_input(
        "체지방률 (%)",
        min_value=3.0,
        max_value=60.0,
        value=20.0,
        step=0.1
    )

    muscle_mass = st.number_input(
        "근육량 (kg)",
        min_value=10.0,
        max_value=80.0,
        value=30.0,
        step=0.1
    )
    
    st.caption("※ 인바디 측정값이 있다면 그대로 입력하세요.")

# ⭐ 모르는 경우 → 체형 선택

else:

    body_type = st.selectbox(
        "현재 체형을 선택해 주세요",
        [
            "🦴 마른 체형",
            "🙂 보통 체형",
            "💪 근육형",
            "🍔 체지방형",
            "🐷 비만"
        ]
    )

    st.caption("※ 체형 선택 시 평균 체지방률을 기준으로 추정됩니다.")  # ⭐ 추가


if st.button("BMI 계산"):
    
    st.session_state.know_body = know_body   # ⭐ 추가

    bmi = calculate_bmi(height, weight)

    category = bmi_category(bmi)

    intensity = determine_intensity(category)

    calories = calorie_guide(category)

    st.session_state.gender = gender
    st.session_state.bmi = bmi
    st.session_state.category = category
    st.session_state.intensity = intensity
    st.session_state.calories = calories
    st.session_state.experience = experience
    st.session_state.bmi_done = True
    
    # ⭐ 체지방률 / 근육량 처리 추가
    
    if know_body == "모름":
        
        st.session_state.body_type = body_type

    if know_body == "알고 있음":

        st.session_state.body_fat = body_fat
        st.session_state.muscle = muscle_mass

    else:
        st.session_state.body_type = body_type   # ⭐ 추가

        body_fat = estimate_body_fat_from_type(body_type)

        fat_mass = weight * (body_fat / 100)

        lean_mass = weight - fat_mass

        muscle_mass = lean_mass * 0.5

        st.session_state.body_fat = round(body_fat, 1)
        st.session_state.muscle = round(muscle_mass, 1)
        

    st.session_state.body_analysis = analyze_body_type(
        bmi,
        st.session_state.body_fat,
        st.session_state.muscle
    )

    st.session_state.bmi_done = True

# -------------------------
# Step2 BMI 결과
# -------------------------

result = None

# ⭐ 체성분 알고 있는지 확인

if st.session_state.bmi_done:

    if st.session_state.know_body == "알고 있음":   # ⭐ 추가

        col1, col2, col3, col4, col5 = st.columns(5)   # ⭐ 추가

        col1.metric("BMI", st.session_state.bmi)
        col2.metric("체지방률", f"{st.session_state.body_fat}%")   # ⭐ 추가
        col3.metric("근육량", f"{st.session_state.muscle}kg")   # ⭐ 추가
        col4.metric("운동 강도", st.session_state.intensity)   # ⭐ 추가
        col5.metric("권장 칼로리", st.session_state.calories)   # ⭐ 추가

    else:   # ⭐ 추가

        col1, col2, col3 = st.columns(3)   # ⭐ 추가

        col1.metric("BMI", st.session_state.bmi)   # ⭐ 추가
        col2.metric("운동 강도", st.session_state.intensity)   # ⭐ 추가
        col3.metric("권장 칼로리", st.session_state.calories)   # ⭐ 추가
    
        if st.session_state.know_body == "모름":   # ⭐ 추가
            st.info("체성분 정보를 입력하면 더 정확한 운동 추천을 받을 수 있습니다.")   # ⭐ 추가
    
    st.subheader("📊 체형 유형 분석")

    if st.session_state.body_analysis:
        st.success(f"당신의 체형 유형은 '{st.session_state.body_analysis}' 입니다.")
    
    # ⭐ 체형 설명
    body_comment = {
        "마른 체형": "근력 운동과 충분한 영양 섭취가 필요합니다.",
        "균형 체형": "현재 체형을 유지하면서 균형 잡힌 운동을 추천합니다.",
        "근육형": "근육량이 높은 체형입니다. 유지 운동을 추천합니다.",
        "마른 비만": "체지방 감소와 근력 운동이 필요합니다.",
        "체지방형": "유산소 운동과 근력 운동 병행을 추천합니다.",
        "비만 체형": "체지방 감소 중심의 운동이 필요합니다."
    }

    st.info(f"💡 {body_comment[st.session_state.body_analysis]}")

    # BMI 수치 시각화
    st.subheader("⭐BMI 그래프⭐")
    st.caption("※BMI라는 숫자만으로 정확한 비만도를 판단할 수는 없습니다. 특히 근육량이 많은 사람에게는 더욱 그렇습니다. 진짜 중요한 것은 체성분의 비율입니다.")
    category = st.session_state.category

    bmi = st.session_state.bmi

    fig = go.Figure(go.Indicator(
        mode = "gauge+number",
        value = bmi,
        title = {'text': "BMI"},
    
        gauge = {
            'axis': {'range': [10, 40]},
        
            'bar': {'color': "darkblue"},
        
            'steps': [
                {'range': [10, 18.5], 'color': "#87CEFA"},   # 저체중
                {'range': [18.5, 23], 'color': "#90EE90"},   # 정상
                {'range': [23, 25], 'color': "#FFD700"},     # 과체중
                {'range': [25, 40], 'color': "#FF7F7F"}      # 비만
            ],
        
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': bmi
            }
        }
    ))

    st.plotly_chart(fig, use_container_width=True)
    
    if st.session_state.know_body == "모름":
        st.caption("※ 체지방률과 근육량은 체형을 기준으로 추정된 값이며 실제 인바디 측정과 차이가 있을 수 있습니다.")   # ⭐ 체지방률 / 근육량이 추정값인지 확인
    
    st.warning(
        "단, 식단🥩은 개인의 알러지나🤢 지병🤒에 따라 달라질 수 있으므로, 반드시! 전문의👨‍⚕️와 상담하시기 바랍니다."
    )
    

    # -------------------------
    # Step3 목표 선택
    # -------------------------

    st.header("3️⃣ 운동 목표")

    goal = st.selectbox(
        "운동 목표",
        ["지방 연소", "근력 증강", "현상태 유지"]
    )

    if st.button("AI 운동 추천 받기"):
        prompt = f"""
                    사용자의 성별은 {st.session_state['gender']}이다.
                    사용자의 BMI는 {st.session_state.bmi}이다.
                    BMI 분류는 {st.session_state.category}이다.
                    체형 유형: {st.session_state.body_analysis}이다   # ⭐ 추가
                    체지방률은 {st.session_state.body_fat}%이다.   # ⭐ 추가
                    근육량은 {st.session_state.muscle}kg이다.   # ⭐ 추가
                    
                    운동 강도는 {st.session_state.intensity}이다.
                    운동 경험 수준은 {st.session_state.experience}이다.
                    운동 목표는 {goal}이다.
                    
                    체형 유형에 맞는 운동 전략을 먼저 고려하고 루틴을 작성해라.
                    
                    체형별 기본 전략
                    - 마른 체형 → 근비대 중심 근력 운동
                    - 균형 체형 → 근력 + 유산소 균형
                    - 근육형 → 근력 유지 및 고강도 운동
                    - 마른 비만 → 체지방 감소 + 근력 운동
                    - 체지방형 → 유산소 + 근력 병행
                    - 비만 체형 → 체지방 감소 중심 운동
                    
                    위 정보를 기반으로
                    1주일 운동 루틴을 작성해라.

                    [작성 규칙]
                    1. 반드시 반말 사용
                    2. 문장마다 이모지 2개 이상 사용
                    3. 초보자도 이해할 수 있게 설명
                    4. 각 운동은 "N세트 x N회" 형식
                    5. 하루 운동 시간 포함
                    6. 성별에 맞는 운동 추천
                    7. 부상 방지 문장 1개 포함
                    8. 마지막 문장은 동기부여 문장으로 끝내라
                    9. 식단은 작성하지 말고 아래 경고문만 출력
                """
        prompt = re.sub('\s+', ' ', prompt.strip())

        with st.spinner(f'{model_name} 모델이 답변을 생성 중입니다...'):
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "너는 전문 헬스 트레이너다."},
                    {"role": "user", "content": prompt}
                ],
                temperature = 0.6,
                stream=True
            )

        st.header("🏋️ AI 추천 운동 루틴")
        
        
        result = st.empty()
        res = result.write_stream(response)
        st.session_state.routine_done = True
        st.session_state.routine_result = res

if st.session_state.routine_result:
    try:
        result.empty()
    except:
        pass
    st.write(st.session_state.routine_result)

# -------------------------
# 루틴 결과
# -------------------------

if st.session_state.routine_result:

    pdf_file = create_pdf(st.session_state.routine_result)

    st.download_button(
        label="📄 운동 루틴 PDF 다운로드",
        data=pdf_file,
        file_name="workout_routine.pdf",
        mime="application/pdf"
    )

# -------------------------
# Step4 챗봇 (루틴 생성 후 등장)
# -------------------------

if st.session_state.routine_done:

    st.header("4️⃣ 추가 질문 챗봇 💬")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_input = st.chat_input("운동 관련 질문을 해봐!")

    if user_input:

        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        with st.chat_message("user"):
            st.markdown(user_input)
        
        chat_prompt = f"""  # ⭐ 수정
        너는 헬스 트레이너다.
        트레이너 관점에서 사용자 질문에 답변해라.
        아래 범위의 질문은 모두 운동 관련 질문으로 간주하고 답변해라.
        - 운동 루틴 추천
        - 특정 부위 운동 추천
        - 스트레칭 추천
        - 워밍업, 쿨다운, 자세교정용 가벼운 동작
        - 허리, 목, 어깨, 무릎 등 특정 부위의 가벼운 불편함 완화를 위한 일반적인 스트레칭

        특히 "허리 스트레칭", "허리 아픈데 스트레칭 알려줘", "목 스트레칭 추천해줘" 같은 질문도 운동 관련 질문으로 보고 반드시 답변해라.
        오직 운동/스트레칭과 전혀 관계없는 질문일 때만 아래처럼 답변해라.
        
        "운동 관련 질문만 할 수 있어 💪 다시 질문해봐!"
        
        성별: {st.session_state.gender}
        BMI: {st.session_state.bmi}
        BMI 분류: {st.session_state.category}
        운동 경험: {st.session_state.experience}
        체형 유형: {st.session_state.body_analysis}이다   # ⭐ 추가
        체지방률은 {st.session_state.body_fat}%이다.   # ⭐ 추가
        근육량은 {st.session_state.muscle}kg이다.   # ⭐ 추가

        사용자 질문:
        {user_input}
        
        
        체형 유형에 맞는 운동 전략을 먼저 고려하고 루틴을 작성해라.
        사용자가 스트레칭을 물어보면 운동 대신 스트레칭 위주로 답변해라.   # ⭐ 수정
        사용자가 통증이나 불편함을 말하면 진단하지 말고, 무리하지 말라는 주의문구를 포함해 안전한 범위의 일반적인 스트레칭만 제안해라.   # ⭐ 수정
        
        
        조건
        1. 반말로 설명
        2. 이모지 사용 문장당 2개.
        3. 초보자도 이해하게 설명
        4. 운동 또는 스트레칭 종류 3가지만 추천   # ⭐ 수정
        5. 운동은 "N세트 x N회", 스트레칭은 "N세트 x N초 유지" 또는 "N세트 x N회" 형식   # ⭐ 수정
        6. 무리하면 중단하라는 안전 문구 1개 포함   # ⭐ 수정
        7. 각 성별로 운동추천 제안
        """
        chat_prompt = re.sub('\s+', ' ', chat_prompt.strip())

        with st.chat_message("assistant"):

            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "너는 전문 헬스 트레이너다. 운동, 스트레칭, 워밍업, 쿨다운 질문은 모두 답변 대상이다. 특히 허리 스트레칭 같은 질문도 운동 관련 질문으로 간주한다. 통증이 언급되면 진단하지 말고 안전한 일반 스트레칭과 주의문구를 안내해라."},  # ⭐ 수정
                    {"role": "user", "content": chat_prompt}
                ],
                stream=True
            )

            ai_response = st.write_stream(response)

        st.session_state.messages.append({
            "role": "assistant",
            "content": ai_response
        })
