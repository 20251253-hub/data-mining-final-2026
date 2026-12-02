# 보고서 생성과 검수

PowerShell OpenCode의 실제 `upstage/solar-pro4`로 작성한 [영문 PDF](final_report.pdf)와 [DOCX](final_report.docx)를 준비했다. 시각화 개정본은 PDF 9쪽, 표 3개, 그림 5개이며 독립 과학 검토와 자동 보고서 검사 98개를 통과했다. 근거 추적 도식으로 기존 대사 그림을 교체하고 필터·출처 민감도 그림을 추가했다. 앞선 생성본은 검토에서 반려하고 skill을 수정한 뒤 Solar로 다시 작성했다. [검토 이력과 한계](review_log.md), [시각화 선정 이유](../experiment/visualization_review.md), [12월 7일 완료 계획](../PROJECT_SCHEDULE.md).

## 재현 순서

프로젝트 루트의 현재 Python 환경에서 실행한다. 저장된 Solar 보고서를 공개 파일만으로 재현하고 검증하는 명령은 아래와 같다. 새 디렉터리에서 분석과 그림·DOCX·PDF를 다시 생성하며, 모델 호출이나 원본 수업 자료 없이 수행한다.

```powershell
python experiment/reproduce_report.py
```

직접 실행하거나 새 Solar 보고서를 생성하려면 다음 순서를 따른다. 첫 두 줄은 고정 데이터의 오프라인 재현이다. `run_solar_report.py`만 사용자 OpenCode를 통해 모델을 호출하며 계정 사용량이 발생한다. 기존 보고서 조판만 재현할 때는 해당 모델 호출을 생략한다. 새 모델 응답은 다시 과학·조판 검수를 받아야 한다.

```powershell
python experiment/run.py
python experiment/visualization_v2/run.py
python skill/run_solar_report.py
python experiment/render_report.py --html-output report/final_report_print.html
& .\experiment\export_report_pdf.ps1
python experiment/verify_report.py
powershell -NoProfile -File experiment/render_pdf_pages.ps1 -PdfPath report/final_report.pdf -OutputDirectory report/review_pages
```

새 보고서 생성 없이 조판만 재현하려면 `render_report.py`부터 실행한다. 현재 생성본의 과학적 근거와 모델 기록은 공개 파일만으로 검증한다. 큰 준비용 번들은 재생성할 수 있으며 저장된 보고서 검증의 필수 파일이 아니다. 실행별 원 응답과 입력은 `private/`에 개별 보관하며 공개 Git 대상에서 제외한다.

새 모델 호출은 비결정적이므로 새 보고서마다 자동 검사와 과학적 검토를 반복한다. 생성기가 표·인용 형식 오류를 발견하면 채택하지 않고 private 로그에 원 응답을 보관한다. `revise_solar_report.py`, `correct_solar_report.py`, `revise_visualizations.py`, `finalize_visualization_text.py`는 특정 수정 계약 및 재합성에 쓰인 이력 코드이며, 이미 수정된 보고서에 반복 실행하는 일반 재생성 명령이 아니다. 새 보고서는 위의 `run_solar_report.py`로 생성한다.

## 입력과 저자성

- `solar_input_bundle.json`: 분석 검증을 통과하고 현재 SHA-256이 일치하는 근거 묶음이다. `REPORT_READY`는 입력 준비 상태이며 최종 보고서 완료 상태가 아니다. 검증 오류나 원천 변경이 있으면 생성기가 중단한다.
- `solar_evidence_digest.json`: 검증된 CSV의 필요한 행·열을 값 변경 없이 선별한 입력이다. 원천 해시, skill, 24개 항목의 인용 목록과 실제 분석 결과를 포함한다. 전체 목록을 모두 보고서에서 인용해야 하는 것은 아니다.
- `solar_report.json`: 실제 Solar 응답과 같은 모델의 수정본으로 구성한 본문·제목·표·캡션이다. 모델이 선택한 출처 ID의 인용 괄호와 서지 메타데이터는 코드로 배치한다. 다른 모델이나 사람이 서술 문장을 직접 수정하지 않는다. 오류는 원천/분석/skill에 반영한 후 다시 생성한다.
- `solar_base.json`, `solar_revision*.json`, `solar_corrections.json`과 대응 manifest: 최초 생성본과 Solar의 교체 문장 및 수정 계보다. 검증기는 이 파일들을 다시 합성하여 최종 JSON과 동일한지 검사한다. 거절된 중간 문장은 이력 보존 목적이며 제출 보고서로 사용하지 않는다.
- `generation_manifest.json`: 요청·응답에 기록된 provider/model, 세션 ID, 입력·출력 해시, 완료 상태, OpenCode가 보고한 사용량을 남긴다. 모델은 공식 Solar Pro4 별칭이며 특정 snapshot으로 고정했다고 주장하지 않는다.
- `visualization_base.json`, `solar_visualization_pre_final.json`, `solar_visualization_revision.json`, `solar_visualization_text_corrections.json`과 대응 manifest: 4개 그림 보고서에서 5개 그림 보고서로의 실제 Solar 개정 및 마지막 세 문단 교정 계보다. 공개 검증기가 이전 교정 계보까지 이어서 다시 합성한다. 생성 당시 manifest의 `pending` 상태는 당시 기록이며 최종 검토 여부는 `release_review.json`을 확인한다.
- 프로젝트 `opencode.json`은 `solar-report` 에이전트를 Solar에 고정하고 파일 변경·외부 탐색·다른 에이전트 호출을 제한한다. 인증 정보는 프로젝트 파일에 넣지 않는다. 출력은 JSON 모드로 요청한다.

작성 지침은 [SKILL.md](../skill/SKILL.md), [구성 지침](../skill/report_brief.md), [생성 요청](../skill/solar_request.md)이다. 실행 방법과 모델 설정은 [OpenCode 공식 CLI 안내](https://opencode.ai/docs/cli/commands/)와 [Upstage API](https://console.upstage.ai/api/chat)로 확인했다.

## 문서 형식과 검증 범위

`final_report.docx`와 `final_report.pdf`는 같은 Solar JSON에서 만들어진다. 이 환경에서는 Word COM 변환이 멈추는 현상이 있어, 기본 PDF 경로는 로컬 Chrome/Edge의 HTML 인쇄다. Word 경로는 별도 `-UseWord` 옵션이며 현재 환경에서 검증된 경로가 아니다. DOCX와 PDF의 페이지 배치는 서로 다를 수 있다. **제출 분량은 검증된 PDF의 전체 페이지 수로 판단한다.** 목표 8–12쪽, 상한 20쪽이다.

`render_manifest.json`은 DOCX 문장·표 셀의 원문 일치와 그림 해시를 기록한다. `export_manifest.json`은 PDF 생성 경로와 페이지 수를 기록한다. `report_validation.json`은 저자성 기록, 재합성, 원천 CSV·현재 분석 결과·문서 해시, 인용 ID·서지 일치, PDF 텍스트 보존과 페이지 상한을 검사한다. 준비 번들의 과거 해시와 현재 데이터의 일치는 서로 다른 검사다. 모델 저자성은 저장된 OpenCode의 provider/model 기록에 근거하며 제공자 서버의 독립 인증을 뜻하지 않는다. 자동 검사는 과학적 해석이나 인용 문장과 원 논문의 일치까지 증명하지 않으므로 독립 검토와 PDF 페이지 육안 점검도 수행한다.

`private/`의 거절된 생성본이나 `REPORT_READY` 표시만으로 최종 제출 완료를 주장하지 않는다. 현재 검수 결과와 남은 과제는 검토 이력에 기록한다.
