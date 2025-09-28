import base64
from langchain_google_genai import ChatGoogleGenerativeAI  # Google Gemini 모델을 LangChain에서 사용하기 위한 클래스
from langchain_core.messages import HumanMessage            # 대화형 메시지 형식 (텍스트/이미지 입력 등)
from langchain_core.prompts import ChatPromptTemplate       # 프롬프트 템플릿을 정의하기 위한 클래스
from dotenv import load_dotenv                              # .env 파일의 환경변수 불러오기
from langchain_core.output_parsers import JsonOutputParser  # 모델 출력을 JSON으로 파싱
import json
import os
import re
from operator import itemgetter

# .env 파일 안에 저장된 환경 변수 불러오기 (API 키 등)
load_dotenv()
os.makedirs("results", exist_ok=True)


# ==============================
# 🔹 1. 이미지 파일을 Base64로 변환
# ==============================
def encode_image(image_path):
    """
    이미지 파일을 Base64 문자열로 인코딩하는 함수.
    LLM에 이미지를 입력할 때는 파일이 아니라 문자열로 보내야 하기 때문에 필요함.
    """
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

# 전체 결과를 저장할 딕셔너리 (JSON 구조로 저장 예정)
all_results = {}

# ==============================
# 🔹 2. LLM (Google Gemini 모델) 불러오기
# ==============================
llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash")

# ==============================
# 🔹 3. 포스터 분석 (미적 요소 요약, 그래픽 디자인 요약)
# ==============================
def summary_poster_by_element_of_art(image_path):
    """
    하나의 포스터 이미지를 입력받아,
    '선, 색, 형태, 질감' 같은 미적 요소별 분석 결과를 JSON으로 반환.
    """
    base64_image = encode_image(image_path)

    # 모델 입력 메시지: 텍스트 설명 + 이미지(Base64)
    message = HumanMessage(
        content=[
            {"type": "text", "text": art_summary_prompt},  # 분석 지시 프롬프트
            {
                "type": "image_url",  # 이미지 입력
                "image_url": {
                    "url": f"data:image/jpeg;base64,{base64_image}"
                }
            }
        ]
    )

    # 모델 실행 (Gemini 호출)
    response = llm.invoke([message])

    # 결과를 JSON으로 변환
    try:
        result = response.content.replace("```json", "").replace("```", "")
        result = json.loads(result)  # JSON 파싱
    except:
        # JSON 오류가 날 경우 재시도 + 불필요한 쉼표 제거
        response = llm.invoke([message])
        result = response.content.replace("```json", "").replace("```", "")
        result = re.sub(r',(\s*[}\]])', r'\1', result)  # 잘못된 쉼표 제거
        result = json.loads(result)
    return result

def summary_graphic_design(image_path):
    """
    하나의 포스터 이미지를 입력받아,
    그래픽 디자인 요약 결과를 JSON으로 반환.
    """
    base64_image = encode_image(image_path)
    
    message = HumanMessage(
        content=[
            {"type": "text", "text": graphic_design_prompt},  # 분석 지시 프롬프트
            {
                "type": "image_url",  # 이미지 입력
                "image_url": {
                    "url": f"data:image/jpeg;base64,{base64_image}"
                }
            }
        ]
    )

    # 모델 실행 (Gemini 호출)
    response = llm.invoke([message])

    # 결과를 JSON으로 변환
    try:
        result = response.content.replace("```json", "").replace("```", "")
        result = json.loads(result)  # JSON 파싱
    except:
        # JSON 오류가 날 경우 재시도 + 불필요한 쉼표 제거
        response = llm.invoke([message])
        result = response.content.replace("```json", "").replace("```", "")
        result = re.sub(r',(\s*[}\]])', r'\1', result)  # 잘못된 쉼표 제거
        result = json.loads(result)
    return result

def summary_graphic_principle(image_path):
    """
    하나의 포스터 이미지를 입력받아,
    그래픽 원칙 요약 결과를 JSON으로 반환.
    """
    base64_image = encode_image(image_path)
    
    message = HumanMessage(
        content=[
            {"type": "text", "text": graphic_principle_prompt},  # 분석 지시 프롬프트
            {
                "type": "image_url",  # 이미지 입력
                "image_url": {
                    "url": f"data:image/jpeg;base64,{base64_image}"
                }
            }
        ]
    )

    # 모델 실행 (Gemini 호출)
    response = llm.invoke([message])
    
    # 결과를 JSON으로 변환
    i = 0
    pass_flag = False
    while i<5:
        try:
            response = llm.invoke([message])
            result = response.content.replace("```json", "").replace("```", "")
            result = re.sub(r',(\s*[}\]])', r'\1', result)  # 잘못된 쉼표 제거
            result_split = result.split("{\n")
            if len(result_split) > 2:
                result_split[0] = ""
                result = "{\n".join(result_split)
            result = json.loads(result)
            i += 5
            pass_flag = True
        except:
            i += 1
            print(f"🔄 그래픽 원칙 요약 재시도 {i}번")
    if pass_flag:
        return result
    else:
        raise Exception("그래픽 원칙 요약 실패")
        
    


# ==============================
# 🔹 4. 키워드 추출
# ==============================
def extract_keyword_from_poster(elements_of_art):
    """
    미적 요소 JSON을 입력받아, 
    중요한 키워드만 뽑아주는 함수.
    """
    keyword_extract_prompt = ChatPromptTemplate.from_template(art_summary_keyword_prompt)
    chain = keyword_extract_prompt | llm | JsonOutputParser()
    result = chain.invoke({"elements_of_art": elements_of_art})
    return result

def extract_keyword_from_graphic_design(visual_historical_analysis):
    """
    그래픽 디자인 JSON을 입력받아, 
    중요한 키워드만 뽑아주는 함수.
    """
    keyword_extract_prompt = ChatPromptTemplate.from_template(graphic_design_keyword_prompt)
    chain = keyword_extract_prompt | llm | JsonOutputParser()
    result = chain.invoke({"visual_historical_analysis": visual_historical_analysis})
    return result

def extract_keyword_from_graphic_principle(graphic_principle):
    """
    그래픽 원칙 JSON을 입력받아, 
    중요한 키워드만 뽑아주는 함수.
    """
    keyword_extract_prompt = ChatPromptTemplate.from_template(graphic_principle_keyword_prompt)
    chain = keyword_extract_prompt | llm | JsonOutputParser()
    result = chain.invoke({"graphic_principle": graphic_principle})
    return result

# ==============================
# 🔹 5. 분석할 이미지 그룹 설정
# ==============================
try:
    with open("results/all_results.json", "r", encoding="utf-8") as f:
        all_results = json.load(f)
        run_group_names = list(all_results.keys())
except:
    run_group_names = []
for group_name in os.listdir("data"):
    if group_name in run_group_names:
        continue
    if ".DS_Store" in group_name:
        continue
    os.makedirs(f"results/{group_name}", exist_ok=True)
    os.makedirs(f"results/{group_name}/images", exist_ok=True)

    print(f"🏁 {group_name} 그룹 시작")
    all_results[group_name] = {}

    # 이미지가 저장된 경로 (예: data/olympic_posters/)
    image_group_path = f"data/{group_name}/"

    # 프롬프트(명령어) 파일 불러오기
    with open("prompts/art_summary.txt", "r", encoding="utf-8") as f:
        art_summary_prompt = f.read()  # 포스터 미적 요소 분석 프롬프트
    with open("prompts/art_summary_keyword.txt", "r", encoding="utf-8") as f:
        art_summary_keyword_prompt = f.read()  # 키워드 추출 프롬프트
    with open("prompts/art_summary_group_keyword.txt", "r", encoding="utf-8") as f:
        art_summary_group_keywords_prompt = f.read()  # 그룹 키워드 추출 프롬프트
    with open("prompts/graphic_design.txt", "r", encoding="utf-8") as f:
        graphic_design_prompt = f.read()  # 그래픽 디자인 프롬프트
    with open("prompts/graphic_design_keyword.txt", "r", encoding="utf-8") as f:
        graphic_design_keyword_prompt = f.read()  # 그래픽 디자인 키워드 추출 프롬프트
    with open("prompts/graphic_design_group_keyword.txt", "r", encoding="utf-8") as f:
        graphic_design_group_keywords_prompt = f.read()  # 그래픽 디자인 그룹 키워드 추출 프롬프트
    with open("prompts/graphic_principle.txt", "r", encoding="utf-8") as f:
        graphic_principle_prompt = f.read()  # 그래픽 원칙 프롬프트
    with open("prompts/graphic_principle_keyword.txt", "r", encoding="utf-8") as f:
        graphic_principle_keyword_prompt = f.read()  # 그래픽 원칙 키워드 추출 프롬프트
    with open("prompts/graphic_principle_group_keyword.txt", "r", encoding="utf-8") as f:
        graphic_principle_group_keywords_prompt = f.read()  # 그래픽 원칙 그룹 키워드 추출 프롬프트


    # 분석할 이미지 파일 리스트 불러오기
    image_files = os.listdir(image_group_path)
    print(f"🔍 {group_name} 그룹 이미지 파일 개수: {len(image_files)}")
    
    # ==============================
    # 🔹 6. 각 이미지에 대해 분석 실행
    # ==============================
    all_results[group_name]['images'] = {}

    for image_file in image_files:
        print(f"🖼️ 이미지 파일: {image_file}")
        img_name, ext = os.path.splitext(image_file)  # 확장자 분리
        image_path = os.path.join(image_group_path, image_file)

        all_results[group_name]['images'][img_name] = {}
        all_results[group_name]['images'][img_name]['aesthetic_summary'] = {}
        all_results[group_name]['images'][img_name]['graphic_design_summary'] = {}
        all_results[group_name]['images'][img_name]['graphic_principle_summary'] = {}
        # (1) 미적 요소 요약
        print("\t▶️ 미적 요소 요약 시작")
        aesthetic_summary = summary_poster_by_element_of_art(image_path)
        print("\t✅ 미적 요소 요약 완료")

        # # (2) 키워드 추출
        elements_of_art_json_string = json.dumps(aesthetic_summary['elements_of_art'], indent=4)
        print("\t▶️ 미적 요소 요약 키워드 추출 시작")
        aesthetic_keyword_result = extract_keyword_from_poster(elements_of_art_json_string)
        print("\t✅ 미적 요소 요약 키워드 추출 완료")

        # # (3) 그래픽 디자인 요약
        print("\t▶️ 그래픽 디자인 요약 시작")
        graphic_design_summary = summary_graphic_design(image_path)
        print("\t✅ 그래픽 디자인 요약 완료")

        # # (4) 그래픽 디자인 키워드 추출
        print("\t▶️ 그래픽 디자인 키워드 추출 시작")
        graphic_design_keyword_result = extract_keyword_from_graphic_design(graphic_design_summary['visual_historical_analysis'])
        print("\t✅ 그래픽 디자인 키워드 추출 완료")

        # (5) 그래픽 원칙 요약
        print("\t▶️ 그래픽 원칙 요약 시작")
        graphic_principle_summary = summary_graphic_principle(image_path)
        print("\t✅ 그래픽 원칙 요약 완료")

        # (6) 그래픽 원칙 키워드 추출
        print("\t▶️ 그래픽 원칙 키워드 추출 시작")
        graphic_principle_keyword_result = extract_keyword_from_graphic_principle(graphic_principle_summary['principles_of_design'])
        print("\t✅ 그래픽 원칙 키워드 추출 완료")

        # # (7) 결과 합치기
        aesthetic_summary['keyword'] = aesthetic_keyword_result
        graphic_design_summary['keyword'] = graphic_design_keyword_result
        graphic_principle_summary['keyword'] = graphic_principle_keyword_result
        all_results[group_name]['images'][img_name]['aesthetic_summary'] = aesthetic_summary
        all_results[group_name]['images'][img_name]['graphic_design_summary'] = graphic_design_summary
        all_results[group_name]['images'][img_name]['graphic_principle_summary'] = graphic_principle_summary

        # # (6) 개별 이미지 결과를 JSON 파일로 저장
        with open(f"results/{group_name}/images/{img_name}.json", "w") as f:
            json.dump(all_results[group_name]['images'][img_name], f, indent=4)
        with open(f"results/{group_name}/images/{img_name}.json", "r") as f:
            all_results[group_name]['images'][img_name] = json.load(f)

    # ==============================
    # 🔹 7. 그룹 키워드 추출 (전체 이미지 기반)
    # ==============================
    print("▶️ 그룹 키워드 추출 시작")

    # 이미지별 키워드 모으기
    aesthetic_keywords_dict = {}
    graphic_design_keywords_dict = {}
    graphic_principle_keywords_dict = {}
    for image_name in all_results[group_name]['images'].keys():
        aesthetic_keywords_dict[image_name] = all_results[group_name]['images'][image_name]['aesthetic_summary']['keyword']
        graphic_design_keywords_dict[image_name] = all_results[group_name]['images'][image_name]['graphic_design_summary']['keyword']
        graphic_principle_keywords_dict[image_name] = all_results[group_name]['images'][image_name]['graphic_principle_summary']['keyword']
    # 그룹 단위 키워드 분석 실행
    aesthetic_group_keywords_chain = {
        "keywords_dict": itemgetter("keywords_dict")
        } | ChatPromptTemplate.from_template(art_summary_group_keywords_prompt) | llm | JsonOutputParser()

    graphic_design_group_keywords_chain = {
        "keywords_dict": itemgetter("keywords_dict")
        } | ChatPromptTemplate.from_template(graphic_design_group_keywords_prompt) | llm | JsonOutputParser()

    graphic_principle_group_keywords_chain = {
        "keywords_dict": itemgetter("keywords_dict")
        } | ChatPromptTemplate.from_template(graphic_principle_group_keywords_prompt) | llm | JsonOutputParser()

    aesthetic_group_keywords_result = aesthetic_group_keywords_chain.invoke({
        "keywords_dict": aesthetic_keywords_dict
    })
    print("✅ 그룹 키워드 1 추출 완료")
    graphic_design_group_keywords_result = graphic_design_group_keywords_chain.invoke({
        "keywords_dict": graphic_design_keywords_dict
    })
    print("✅ 그룹 키워드 2 추출 완료")
    graphic_principle_group_keywords_result = graphic_principle_group_keywords_chain.invoke({
        "keywords_dict": graphic_principle_keywords_dict
    })
    print("✅ 그룹 키워드 3 추출 완료")

    # 결과 저장
    all_results[group_name]['group_keywords'] = {}
    all_results[group_name]['group_keywords']['aesthetic_summary'] = aesthetic_group_keywords_result
    all_results[group_name]['group_keywords']['graphic_design_summary'] = graphic_design_group_keywords_result
    all_results[group_name]['group_keywords']['graphic_principle_summary'] = graphic_principle_group_keywords_result

    # Group results to JSON file
    with open(f"results/{group_name}/results.json", "w") as f:
        json.dump(all_results[group_name], f, indent=4)

with open("results/all_results.json", "w") as f:
    json.dump(all_results, f, indent=4)