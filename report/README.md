# 보고서 생성과 검수

GitHub 파일에서 독립 실행 Q·R을 수행했고, 1개 원고가 과학·편집·전 페이지 검수를 통과했다. 사전에 정한 기준으로 Q를 채택했다. 제출본은 PDF 11쪽, 참고문헌 포함 약 3,214단어이며 그림 5개와 표 3개를 담았다. 교수님 열람 설정과 실제 제출은 남아 있다. [영문 PDF](final_report.pdf) · [DOCX](final_report.docx) · [독립 실행](metadata_checks/summary.json) · [최종 검토](release_review.json)

## 제출 파일에서 처음부터 생성

기존 원고나 채팅 기록 없이 재현하는 기본 진입점은 다음과 같다. Windows, Python 3.14.7, OpenCode 2.1.0, Chrome 또는 Edge, 실행자의 Upstage API 키가 필요하다. 설치와 키의 안전한 전달 방법은 [재현 안내](../REPRODUCING.md)를 따른다.

```powershell
python experiment/regenerate_report.py --generate
```

명시한 데이터·코드·skill만 복사한 빈 프로젝트에서 분석, 그림, 신규 원고와 PDF/DOCX를 만든다. 출력은 새 작업 폴더의 `project/report/`에 저장한다. Q·R은 별도 GitHub 다운로드와 새 세션에서 시작했고, 검증된 I 실행 환경만 재사용했다. 실제 두 후보의 통과·탈락 여부는 기록에서 구분한다. [최신 실행 기록](metadata_checks/summary.json) · [I의 별도 설치 시험](quality_checks/trial_I/)

생성물에는 본문·표·캡션의 내용 심사가 추가로 필요하다. 자동 검사는 형식·저자성·원천 해시와 알려진 오류를 확인한다. 자동 검증 결과의 `generated_pending_scientific_review`는 내용 심사 전이라는 뜻이다. 독립 심사에서 원천과 대조한 결과와 전 페이지 배치 검수는 [새 생성 검토 기록](fresh_generation_review.md)에서 확인한다.

## 입력과 저자성

- `solar_input_bundle.json`: 분석·원천 해시 검사를 통과한 입력 묶음. 재생성 가능한 큰 파일이므로 Git 대상에서 제외한다. `REPORT_READY`는 입력 준비 상태다.
- `solar_evidence_digest.json`: 원천 CSV에서 필요한 행·열을 선별한 값, 원천 해시, 작성 지침과 인용 registry. 이전 보고서 문장은 포함하지 않는다.
- `solar_content.json`: Solar Pro4 새 세션의 원응답 바이트. 새 생성의 `schema_version: 5`는 영문 본문과 캡션, 구조화한 집계, 임상 연구별 출처·측정값, 후속 연구 설계와 해석을 한 응답에 담는다.
- `solar_report.json`: 조판할 데이터와 영문 서술. 코드는 표 2의 출처별 건수·단위, 표 3의 출처·검토 범위와 E01의 평가변수별 값·단위·p값, 6절의 설계 값을 원천과 대조하고 표시한다. 추가로 조회·반환 ID 구분, 엄격 필터, E01 설계, 신원 연결 범위와 ChEMBL 수집 형태·합산 건수를 검증해 기존 표·캡션 등에 표시한다. 정확히 중복된 확인 사실은 한 번만 표시하고, 목록 행 수의 검증된 축약 표기는 표준 표기로 표시한다. 그림·번호·인용·서지정보는 코드가 배치하고, Solar의 영문 해석과 원응답 바이트는 보존한다. 이는 검증 사실의 기계적 표시이며 사람이 원고를 다시 쓰는 방식이 아니다.
- `generation_manifest.json`: 실제 OpenCode의 provider/model, 세션 ID, 입력·출력 해시, 완료 상태와 사용량. 생성 당시의 `pending`은 역사적 상태이며 최종 판정은 `release_review.json`에서 확인한다.
- `render_manifest.json`, `export_manifest.json`, `report_validation.json`: 원문 보존, 그림 해시, PDF 생성 방식·쪽수, 재합성·현재 원천·인용·문서 해시 검증.
- [최신 독립 실행](metadata_checks/summary.json)은 현재 검증의 입력·출력 해시와 원천 심사 결과를 연결한다. 다음은 이전 검증 이력이다: [G의 원천 검토](reliability_checks/prospective_G/scientific_review.json) · [H의 원천 검토](reliability_checks/prospective_H/scientific_review.json) · [이전 채점 모의 실행](grader_checks/summary.json)

과거 `solar_base*`, `solar_revision*`, `solar_corrections*`, `visualization_base*` 및 대응 manifest는 이전의 부분 수정 방식에 대한 기록이다. 이 파일들과 `revise_solar_report.py`, `correct_solar_report.py`, `revise_visualizations.py`, `finalize_visualization_text.py`는 새 생성 입력·진입점에 포함되지 않는다. 현재 원고는 새 원응답 하나에서 재합성한다.

## 별도 검사: 저장 원고 다시 조판

```powershell
python experiment/reproduce_report.py
```

채택한 Q 원고를 모델 호출 없이 다시 조판했다. 분석 CSV 24개와 그림 파일 16개의 해시, DOCX 바이트, PDF 11쪽의 페이지별 추출 텍스트가 일치했고 보고서 검사 87개를 통과했다. 새 원고 생성은 위의 Solar Pro4 명령으로 별도로 실행한다. [저장 원고 재조판 기록](reproduction_validation.json)

## 형식과 한계

최종 DOCX/PDF는 같은 Solar JSON에서 생성한다. 기본 PDF 조판은 로컬 Chrome/Edge의 HTML 인쇄다. Word COM 변환은 이 환경에서 멈춰 검증된 기본 경로로 사용하지 않는다. DOCX와 PDF의 페이지 배치는 다를 수 있으며 **20쪽 상한은 PDF 전체 쪽수**로 확인한다. 본문 10.5 pt, 그림은 본문 너비에 맞추고 캡션과 함께 배치한다.

Solar Pro4는 제공자가 관리하는 모델 별칭이다. temperature 0에서도 새 실행의 문장과 배치는 달라질 수 있다. 계산 결과와 단위·연구 집단·출처 연결·결론 방향·자료 공백을 각각 확인한다. 모델 저자성은 OpenCode의 모델 기록과 저장한 응답 바이트의 비교에 근거한다. 검증은 같은 Windows x64 컴퓨터의 새 환경에서 수행했다. [검증 범위와 한계](fresh_generation_review.md)
