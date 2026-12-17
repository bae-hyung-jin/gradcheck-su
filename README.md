# GradCheck SU

서원대학교 졸업학점 계산기입니다. (데이터베이스 시스템 응용 포트폴리오)

통합정보시스템에서 가져온 성적을 SQL Server에 저장하고, 졸업 기준과 비교한 결과를 데스크톱 화면으로 보여줍니다.

## 주요 기능

- 졸업 요건 충족 여부 조회 (저장 프로시저 `usp_CheckGraduation`)
- 과목 목록, 수강 내역 조회
- 졸업 유형별 기준 학점 조회와 수정
- 통합정보시스템 성적 가져오기 (로그인은 브라우저에서 직접)

## 파일 구성

| 파일 | 역할 |
|---|---|
| `gradcheck_gui_clean.py` | Tkinter 화면 |
| `seowon_core.py` | DB 연결, 조회, 졸업 기준 저장 |
| `seowon.py` | Selenium 성적 수집과 DB 저장 |

## 준비물

- Python 3.12, Tkinter, Chrome
- SQL Server (`localhost:1433`)와 ODBC Driver 18 for SQL Server
- `univ_calc` 데이터베이스
  - 테이블: `SubjectCatalog`, `CourseHistory`, `GraduationRule`
  - 저장 프로시저: `usp_CheckGraduation`

> DB 생성 SQL은 아직 이 저장소에 없습니다.

## 실행

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # DB 비밀번호 입력
python gradcheck_gui_clean.py
```

Windows에서는 `seowon.py`와 `seowon_core.py`의 `IS_MAC`을 `False`로 바꾸면 Windows 인증으로 접속합니다.

## 주의

`.env`와 `all_grade_history.json`(학번, 성적 포함)은 커밋하지 마세요.
