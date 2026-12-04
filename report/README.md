# 보고서 생성과 검수

채택본은 영문 PDF 11쪽이며 참고문헌을 포함해 약 3,507단어다. GitHub에서 내려받아 새 Python 환경을 설치하고 Solar Pro4로 보고서 생성까지 완료했다. 교수님 열람 설정과 실제 제출은 남아 있다. [영문 PDF](final_report.pdf) · [DOCX](final_report.docx) · [전체 실행 기록](github_full_generation_validation.json) · [최종 검토](release_review.json) · [과거 검토 이력](review_log.md)

## 제출 파일에서 처음부터 생성

기존 원고나 채팅 기록 없이 재현하는 기본 진입점은 다음과 같다. Windows, Python 3.14.7, OpenCode 2.1.0, Chrome 또는 Edge, 실행자의 Upstage API 키가 필요하다. 설치와 키의 안전한 전달 방법은 [재현 안내](../REPRODUCING.md)를 따른다.

```powershell
python experiment/regenerate_report.py --generate
```

명시한 데이터·코드·skill만 복사한 빈 프로젝트에서 분석, 그림, 신규 원고와 PDF/DOCX를 만든다. 출력은 새 작업 폴더의 `project/report/`에 저장한다. 다른 검증 실행은 고정 패키지 23개를 설치해 검증했던 가상환경을 재사용하고 빈 프로젝트와 새 Solar Pro4 세션을 만들었다. 입력 79개와 분석 CSV 24개, 그림 파일 16개, 검증 기록과 모델 입력 파일 6개의 해시가 일치했다. 두 원고의 핵심 결론을 각각 원천과 대조했다. [두 실행의 원천 검토](fresh_generation_review.md)

생성물에는 본문·표·캡션의 내용 심사가 추가로 필요하다. 자동 검사는 형식·저자성·원천 해시와 알려진 오류를 확인하며 과학적 정확성 전체를 증명하지 않는다. 자동 검증 결과의 `generated_pending_scientific_review`는 내용 심사 전이라는 뜻이다. 두 독립 생성의 원천 기반 심사와 결과 비교는 [새 생성 검토 기록](fresh_generation_review.md)에 보존한다.

## 입력과 저자성

- `solar_input_bundle.json`: 분석·원천 해시 검사를 통과한 입력 묶음. 재생성 가능한 큰 파일이므로 Git 대상에서 제외한다. `REPORT_READY`는 입력 준비 상태다.
- `solar_evidence_digest.json`: 원천 CSV에서 필요한 행·열을 선별한 값, 원천 해시, 작성 지침과 인용 registry. 이전 보고서 문장은 포함하지 않는다.
- `solar_content.json`: Solar Pro4 새 세션의 원응답 바이트. 한 응답에 영문 본문, 표와 출처별 활용 설명, 캡션, 구조화한 집계·후속 연구 설계 값과 해석을 담는다. 새 생성은 `schema_version: 3`을 사용한다.
- `solar_report.json`: 코드가 원응답의 출처별 건수·단위와 후속 연구 설계 항목을 검증한다. 표 2는 검증한 집계를 표시하며 DailyMed는 제품 라벨 1건에서 정리한 근거 기록 4건으로 집계한다. 6절은 종합과 재현 설명 두 본문 문단 사이에 설계 항목을 표시한다. 설계 바로 뒤에 Solar가 쓴 데이터 현황·보정·결과 해석의 짧은 문장 세 개를 한 문단으로 배치한다. 코드가 그림·번호·인용 표시·서지정보를 배치하며 Solar가 쓴 영문 서술은 그대로 사용한다.
- `generation_manifest.json`: 실제 OpenCode의 provider/model, 세션 ID, 입력·출력 해시, 완료 상태와 사용량. 생성 당시의 `pending`은 역사적 상태이며 최종 판정은 `release_review.json`에서 확인한다.
- `render_manifest.json`, `export_manifest.json`, `report_validation.json`: 원문 보존, 그림 해시, PDF 생성 방식·쪽수, 재합성·현재 원천·인용·문서 해시 검증.
- [독립 생성 집계](fresh_generation_validation.json), [채택본 원천 검토](regeneration/selected/scientific_review.json), [반복본 원천 검토](regeneration/replica/scientific_review.json), [채택본 전수 조판 검수](regeneration/selected/root_visual_review.json): 각각 새 생성의 원응답, 입력 일치, 독립 판정과 PDF 해시를 확인할 공개 증거다. 비공개 세션 export에서 답변 바이트와 실제 전달 입증을 확인했고, 공개본에는 이를 검증한 해시·판정을 남겼다.

과거 `solar_base*`, `solar_revision*`, `solar_corrections*`, `visualization_base*` 및 대응 manifest는 이전의 부분 수정 방식에 대한 기록이다. 이 파일들과 `revise_solar_report.py`, `correct_solar_report.py`, `revise_visualizations.py`, `finalize_visualization_text.py`는 새 생성 입력·진입점에 포함되지 않는다. 현재 원고는 새 원응답 하나에서 재합성한다.

## 별도 검사: 저장 원고 다시 조판

```powershell
python experiment/reproduce_report.py
```

채택본의 저장 원고도 다시 조판했다. CSV 24개와 그림 파일 16개, DOCX 해시와 PDF 11쪽의 페이지별 추출 텍스트가 일치했다. 이 재조판에는 모델 호출이 없었다. 이전 형식인 v1·v2의 저장 원고도 재현할 수 있다. [저장본 재현 결과](reproduction_validation.json)

## 형식과 한계

최종 DOCX/PDF는 같은 Solar JSON에서 생성한다. 기본 PDF 조판은 로컬 Chrome/Edge의 HTML 인쇄다. Word COM 변환은 이 환경에서 멈춰 검증된 기본 경로로 사용하지 않는다. DOCX와 PDF의 페이지 배치는 다를 수 있으며 **20쪽 상한은 PDF 전체 쪽수**로 확인한다. 본문 10.5 pt, 그림은 본문 너비에 맞추고 캡션과 함께 배치한다.

Solar Pro4는 제공자가 관리하는 모델 별칭이다. temperature 0에서도 새 실행의 문장과 배치는 달라질 수 있다. 계산 결과와 단위·연구 집단·출처 연결·결론 방향·자료 공백을 각각 확인한다. 모델 저자성은 로컬에 보존한 OpenCode provider/model 기록과 응답 비교에 근거한다. 관찰된 두 실행의 통과는 이후 응답이나 다른 컴퓨터에서의 성공을 보장하지 않는다. [검증 범위와 한계](fresh_generation_review.md)
