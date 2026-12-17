import json
import os
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.common.exceptions import WebDriverException


# =========================
# GradCheck SU - Crawler / Console Helper
# =========================

IS_MAC = True
# 비밀번호는 코드에 적지 않고 .env 파일(또는 환경변수)에서 읽는다.
load_dotenv(Path(__file__).with_name(".env"))
DB_PASSWORD = os.getenv("DB_PASSWORD", "")


# =========================
# DB 연결
# =========================
def get_connection():
    if IS_MAC:
        return pyodbc.connect(
            "DRIVER={ODBC Driver 18 for SQL Server};"
            "SERVER=localhost,1433;"
            "DATABASE=univ_calc;"
            "UID=sa;"
            f"PWD={DB_PASSWORD};"
            "TrustServerCertificate=yes;"
        )

    return pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};"
        "SERVER=localhost;"
        "DATABASE=univ_calc;"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )


# =========================
# 이수구분 코드 매핑
# =========================
def map_category(cmpsj_div_cd):
    """
    통합정보 cmpsjDivCd를 졸업계산용 대분류로 변환
    """

    category_map = {
        "01": "전공",        # 전공필수
        "02": "전공",        # 전공선택

        "03": "교양",        # 교양필수
        "04": "교양",        # 교양선택

        "09": "복수전공",    # 복수전공필수
        "52": "복수전공",    # 복수전공선택

        "06": "일반선택",    # 일반선택
        "05": "일반선택",    # 공통
        "34": "일반선택",    # 교직
        "07": "일반선택",    # 부전공필수
        "51": "일반선택",    # 부전공선택
        "08": "일반선택",    # 교직필수
        "17": "일반선택",    # 교직선택
        "18": "일반선택",    # 선전
        "35": "일반선택",    # 선교
        "26": "일반선택",    # 연계전공선택
        "27": "일반선택",    # 연계전공필수
        "53": "일반선택",    # 융합전공필수
        "54": "일반선택",    # 융합전공선택
        "33": "일반선택",    # 논연
        "80": "일반선택",    # 군이러닝
    }

    return category_map.get(str(cmpsj_div_cd).strip(), "일반선택")


def is_completed_grade(grade_code):
    """
    성적코드를 이수 여부로 변환
    """

    completed_grades = {
        "A+", "A",
        "B+", "B",
        "C+", "C",
        "D+", "D",
        "P"
    }

    return 1 if str(grade_code).strip() in completed_grades else 0


# =========================
# JSON → DB 저장
# =========================
def save_grade_items_to_db(cursor, conn, grade_items):
    """
    통합정보 성적 JSON 리스트를 SubjectCatalog, CourseHistory에 저장
    """

    saved_count = 0
    skipped_count = 0

    for item in grade_items:
        subject_code = str(item.get("subjtCd", "")).strip()
        subject_name = str(item.get("subjtNm", "")).strip()
        category_code = str(item.get("cmpsjDivCd", "")).strip()
        credit_raw = item.get("cmpsjCdt", 0)
        year_raw = item.get("syy", "")
        semester = str(item.get("smtNm", item.get("smtCd", ""))).strip()
        grade_code = str(item.get("cmpsjGradeGrdCd", "")).strip()

        if not subject_name:
            skipped_count += 1
            continue

        try:
            credit = int(float(credit_raw))
        except Exception:
            credit = 0

        try:
            taken_year = int(year_raw)
        except Exception:
            taken_year = 0

        category = map_category(category_code)
        is_completed = is_completed_grade(grade_code)

        # 1. 과목사전 저장 또는 수정
        cursor.execute("""
        SELECT COUNT(*)
        FROM SubjectCatalog
        WHERE SubjectName = ?
        """, (subject_name,))

        exists_subject = cursor.fetchone()[0]

        if exists_subject > 0:
            cursor.execute("""
            UPDATE SubjectCatalog
            SET SubjectCode = ?,
                Category = ?,
                Credit = ?
            WHERE SubjectName = ?
            """, (subject_code, category, credit, subject_name))
        else:
            cursor.execute("""
            INSERT INTO SubjectCatalog
                (SubjectCode, SubjectName, Category, Credit)
            VALUES (?, ?, ?, ?)
            """, (subject_code, subject_name, category, credit))

        # 2. 수강내역 저장 또는 수정
        cursor.execute("""
        SELECT COUNT(*)
        FROM CourseHistory
        WHERE SubjectName = ?
          AND TakenYear = ?
          AND Semester = ?
        """, (subject_name, taken_year, semester))

        exists_history = cursor.fetchone()[0]

        if exists_history > 0:
            cursor.execute("""
            UPDATE CourseHistory
            SET IsCompleted = ?,
                AutoCategory = ?,
                AutoCredit = ?
            WHERE SubjectName = ?
              AND TakenYear = ?
              AND Semester = ?
            """, (
                is_completed,
                category,
                credit,
                subject_name,
                taken_year,
                semester
            ))
        else:
            cursor.execute("""
            INSERT INTO CourseHistory
                (SubjectName, TakenYear, Semester, IsCompleted, AutoCategory, AutoCredit)
            VALUES (?, ?, ?, ?, ?, ?)
            """, (
                subject_name,
                taken_year,
                semester,
                is_completed,
                category,
                credit
            ))

        saved_count += 1

    conn.commit()

    print(f"DB 저장 완료: {saved_count}건, 건너뜀: {skipped_count}건")
    return saved_count


# =========================
# Selenium 보조 함수
# =========================
def find_semester_select(driver):
    """
    화면에서 학기 select 요소를 탐색
    현재 fetch 방식에서는 필수는 아니지만, 기존 호환용으로 유지
    """

    driver.switch_to.default_content()

    selectors = [
        "select",
        "select[name*='smt']",
        "select[id*='smt']",
        "select[name*='Smt']",
        "select[id*='Smt']",
    ]

    for selector in selectors:
        try:
            elements = driver.find_elements(By.CSS_SELECTOR, selector)

            for element in elements:
                options = element.find_elements(By.TAG_NAME, "option")

                if len(options) >= 2:
                    return element

        except Exception:
            pass

    try:
        frames = driver.find_elements(By.TAG_NAME, "iframe")

        for frame in frames:
            driver.switch_to.default_content()
            driver.switch_to.frame(frame)

            for selector in selectors:
                try:
                    elements = driver.find_elements(By.CSS_SELECTOR, selector)

                    for element in elements:
                        options = element.find_elements(By.TAG_NAME, "option")

                        if len(options) >= 2:
                            return element

                except Exception:
                    pass

    except Exception:
        pass

    driver.switch_to.default_content()
    return None


def fetch_grade_json_by_semester(driver, year, semester_code):
    """
    로그인된 브라우저 세션에서 성적 API를 직접 호출한다.
    JSON이 아니라 HTML이 오면 preview를 출력하도록 처리한다.
    """

    api_url = (
        "https://info.seowon.ac.kr/sch/sgra/SgradcCtr/"
        "findGradeMastrDtlsStuList.do?menuId=M106021&pgmId=P004511"
    )

    script = """
    const callback = arguments[arguments.length - 1];

    fetch(arguments[0], {
        method: "POST",
        headers: {
            "accept": "application/json, text/plain, */*",
            "content-type": "application/json",
            "cache-control": "no-cache, no-store"
        },
        body: JSON.stringify({
            dsParam: {
                syy: String(arguments[1]),
                smtCd: String(arguments[2])
            }
        }),
        credentials: "include"
    })
    .then(async response => {
        const text = await response.text();

        try {
            const json = JSON.parse(text);
            callback({
                ok: true,
                status: response.status,
                contentType: response.headers.get("content-type"),
                data: json
            });
        } catch (e) {
            callback({
                ok: false,
                status: response.status,
                contentType: response.headers.get("content-type"),
                error: String(e),
                preview: text.slice(0, 300)
            });
        }
    })
    .catch(error => {
        callback({
            ok: false,
            error: String(error)
        });
    });
    """

    return driver.execute_async_script(
        script,
        api_url,
        str(year),
        str(semester_code)
    )


# =========================
# 응답에서 성적 리스트 찾기
# =========================
def extract_grade_list(data):
    """
    응답 JSON에서 과목 리스트를 찾아 반환
    """

    if not isinstance(data, dict):
        return []

    candidate_keys = [
        "dsSgra211",
        "dsGradeList",
        "dsMastrDtls",
        "dsGradeMastrDtlsStuList",
        "data"
    ]

    for key in candidate_keys:
        value = data.get(key)

        if isinstance(value, list):
            if len(value) == 0:
                return []

            if isinstance(value[0], dict):
                return value

    # 키 이름을 모를 경우 전체 dict 안에서 subjtNm이 있는 리스트 탐색
    for value in data.values():
        if isinstance(value, list):
            if len(value) > 0 and isinstance(value[0], dict):
                if "subjtNm" in value[0] or "subjtCd" in value[0]:
                    return value

    return []


# =========================
# 통합정보 성적 자동 가져오기
# =========================
def import_grade_from_selenium(cursor, conn):
    """
    GUI/콘솔 공용 크롤러 함수

    흐름:
    1. Chrome 브라우저 열기
    2. 사용자가 직접 로그인
    3. 사용자가 직접 성적조회 화면으로 이동
    4. 터미널에서 Enter
    5. 연도/학기별 성적 API 호출
    6. DB 저장
    """

    print("\n[통합정보 성적/과목 자동 가져오기]")

    driver = None

    try:
        chrome_options = Options()
        chrome_options.add_argument("--start-maximized")

        driver = webdriver.Chrome(options=chrome_options)
        driver.set_script_timeout(30)

        start_url = "https://info.seowon.ac.kr"
        driver.get(start_url)

        print("통합정보 브라우저가 열렸습니다.")
        print("브라우저에서 직접 로그인하세요.")
        print("로그인 후 메뉴에서 성적조회 화면까지 직접 이동하세요.")
        input("성적조회 화면이 완전히 보이면 터미널에서 Enter를 누르세요...")

        years_input = input(
            "조회할 연도를 입력하세요. 예: 2022,2023,2024,2025 / Enter 시 2022~2025: "
        ).strip()

        if years_input:
            years = [year.strip() for year in years_input.split(",") if year.strip()]
        else:
            years = ["2022", "2023", "2024", "2025"]

        semester_codes = [
            ("00", "전체"),
            ("10", "1학기"),
            ("11", "여름학기"),
            ("20", "2학기"),
            ("21", "겨울학기"),
        ]

        all_items = []
        seen_keys = set()

        for year in years:
            for smt_cd, smt_name in semester_codes:
                print(f"\n조회 중: {year}년 {smt_name} ({smt_cd})")

                result = fetch_grade_json_by_semester(driver, year, smt_cd)

                if not isinstance(result, dict):
                    print(f"{year}년 {smt_name}: 알 수 없는 응답")
                    continue

                if not result.get("ok"):
                    print(f"{year}년 {smt_name}: JSON 응답 아님")
                    print("상태코드:", result.get("status"))
                    print("Content-Type:", result.get("contentType"))
                    print("오류:", result.get("error"))
                    print("미리보기:", result.get("preview"))
                    continue

                data = result.get("data")
                grade_list = extract_grade_list(data)

                if not grade_list:
                    print(f"{year}년 {smt_name}: 성적 데이터 없음")
                    continue

                new_items = []

                for item in grade_list:
                    key = (
                        item.get("subjtCd"),
                        item.get("syy"),
                        item.get("smtCd"),
                        item.get("gradeSubjtCmpsjNo")
                    )

                    if key not in seen_keys:
                        seen_keys.add(key)
                        new_items.append(item)
                        all_items.append(item)

                if new_items:
                    print(f"{year}년 {smt_name}: {len(new_items)}건 발견")
                    save_grade_items_to_db(cursor, conn, new_items)
                else:
                    print(f"{year}년 {smt_name}: 새 데이터 없음")

        with open("all_grade_history.json", "w", encoding="utf-8") as file:
            json.dump(
                {"dsSgra211": all_items},
                file,
                ensure_ascii=False,
                indent=2
            )

        print("\n성적/과목 자동 가져오기 완료")
        print(f"총 수집 건수: {len(all_items)}")
        print("백업 파일 저장: all_grade_history.json")

    except WebDriverException as e:
        print("\n브라우저가 닫혔거나 Selenium 연결이 끊겼습니다.")
        print("오류 내용:", e)
        raise

    except Exception as e:
        print("\n성적/과목 자동 가져오기 중 오류가 발생했습니다.")
        print("오류 내용:", e)
        raise

    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass


# =========================
# 단독 실행용 간단 메뉴
# =========================
def main():
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()
        print("DB 연결 성공")

        while True:
            print("\n==== GradCheck SU 콘솔 도구 ====")
            print("1. 통합정보 성적/과목 가져오기")
            print("0. 종료")

            choice = input("메뉴 선택: ").strip()

            if choice == "1":
                import_grade_from_selenium(cursor, conn)
            elif choice == "0":
                break
            else:
                print("잘못된 입력입니다.")

    finally:
        try:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
        except Exception:
            pass


if __name__ == "__main__":
    import sys

    if "--crawler" in sys.argv:
        conn = None
        cursor = None

        try:
            conn = get_connection()
            cursor = conn.cursor()

            print("DB 연결 성공")
            import_grade_from_selenium(cursor, conn)

        finally:
            try:
                if cursor:
                    cursor.close()
                if conn:
                    conn.close()
            except Exception:
                pass

    else:
        main()
