# 데이터마이닝 기말과제: INCB 약물과 이상반응 예방

**GitHub에서 내려받은 파일로 새 영문 보고서 생성까지 검증했다.** 채택본은 PDF 11쪽이며 참고문헌을 포함해 약 3,507단어다. 제출 기한은 12월 21일이며 실질적 완성 목표는 **12월 7일**이다. 저장소는 비공개로 유지 중이며 교수님 열람 설정과 실제 제출은 남아 있다. [GitHub 저장소](https://github.com/20251253-hub/data-mining-final-2026) · [최종 PDF](report/final_report.pdf) · [DOCX](report/final_report.docx) · [최종 검수](report/release_review.json) · [재현 안내](REPRODUCING.md)

추가 공지의 목표는 목록 물질의 위험성을 목록 자체로 판정하는 것이 아니라, 공개 데이터와 문헌을 연결하여 **해독·독성 완화 또는 상호작용 이상반응 예방에 관한 검증 가능한 가설**을 만드는 것이다. 이 프로젝트는 마지막 목표에 초점을 둔다. 표적이 겹친다는 이유만으로 상승독성을 선언하지 않는다.

## 연구 질문과 후보 선정

같은 정신과 약물 fluvoxamine을 병용한 benzodiazepine 연구에서, 대사 경로 차이와 개인차 근거가 관찰된 PK 차이를 얼마나 설명하는가? 어떤 결과가 실제 사람 관찰이며, 어떤 연결이 후속 검증 가설인가?

| 역할 | 후보 | 선정 이유와 경계 |
|---|---|---|
| 주 사례 | diazepam–fluvoxamine | INCB PD 006. 직접 사람 PK 연구와 추적 가능한 대사·PGx 근거. 임상 위해 발생률이나 상승독성의 증명은 아님. |
| 비교 사례 | lorazepam–fluvoxamine | INCB PL 004. 같은 병용 성분, 다른 대사 경로, 라벨의 비교 관찰. 주 사례와 서로 다른 연구이며 직접 비교시험이 아님. |
| 개인차 확장 | alprazolam–fluvoxamine | INCB PA 004. 정신과 외래환자 23명의 유전형·병용 PK 자료. 유전형별 임상 위해 추정은 불가. |
| 방향성 반례 | codeine–CYP2D6 억제 항우울제 계열 | 대사 억제가 활성화를 감소시킬 수 있음. 성분별 조합과 CNS 결과를 확인하지 않은 계열 근거를 확대 해석하지 않음. |
| 보류 | methadone–fluvoxamine | 동반 diazepam 등 교란이 있는 사례와 제한적인 PGx 적용성. |
| 범위 비교 | methylphenidate–SSRI 계열 | 정신과 코호트에서 위해 증가가 관찰되지 않은 결과도 보존. 별도 CES1 연구를 같은 환자 자료처럼 합치지 않음. |

선정 기준은 ① 목록·구조 신원, ② 직접 사람 자료와 측정 결과, ③ 반례와 비교 설계, ④ 정신질환 및 개인차 근거, ⑤ 출처 간 ID 연결, ⑥ 작은 발췌본으로 재현 가능한가이다. 희귀성이나 DB 검색 건수만으로 순위를 매기지 않았다. 살충제는 필수가 아니다. [전체 후보표](data/curated/candidate_screen.csv), [근거와 한계](data/curated/clinical_evidence.csv).

## 1. 필요한 파일과 현재 확보 자료

| 폴더 | 핵심 파일·내용 |
|---|---|
| `data/processed/` | INCB 373개 목록 행, 선정 성분 7개, 구조·assay·표적·단백질·경로·질환·PGx·논문 메타데이터. 373은 고유 화합물 수가 아님. |
| `data/curated/` | 후보 비교, 출처를 검토한 근거 17행, 보고된 측정값, 방향과 역할을 구분한 기전 연결. 17은 독립 임상시험 수가 아님. |
| `data/provenance/`, `data/raw/public/` | 요청식·조회일·버전·출처 ID·해시와 선별 API 응답. 원본 DB 전체를 받지 않음. |
| `experiment/` | 수집·정리·분석·검증 코드, 결과 CSV, matplotlib 그림 8종의 PNG/PDF, 수업자료 점검표. |
| `skill/` | 허용되는 주장, 근거·반례 규칙, 분량 제한, Solar Pro4용 입력 생성 코드. |
| `report/` | 채택한 영문 보고서, Solar Pro4 원응답, 독립 반복 생성의 입력·출력 해시와 판정, 조판·인용 검증. |

교수님 원본과 강의자료는 로컬에 보존하고 Git 대상에서 제외했다. 오프라인 분석에는 저장된 정규화 CSV와 공개 API 발췌본을 사용한다. 자세한 필드와 출처는 [데이터 안내](data/README.md)에 있다.

## 2. 데이터베이스별 역할과 연결

| 출처 | 역할 | 주요 연결 키 |
|---|---|---|
| INCB + PubChem | 목록 신원과 구조 검증 | IDS·원문 페이지 → CID·전체 InChIKey |
| ChEMBL | 사람 표적 결합·기능 assay의 activity 레코드 820행, 기전·원문 정보 | ChEMBL 분자/assay/target/document ID, PMID |
| UniProt | 검토된 사람 단백질과 유전자 ID | accession → Ensembl 안정 ID |
| Reactome | 선택 단백질의 경로 소속 | UniProt accession → Reactome stable ID |
| Open Targets | 강박장애 관련 근거 302행의 유형별 분석 | MONDO_0008114 ↔ Ensembl, datasource |
| ClinPGx + CPIC | 약물–유전자 근거 수준, 가이드라인 맥락 | 약물명·유전자·annotation ID·PMID |
| PubMed + DailyMed | 직접 병용 관찰과 규제 라벨 문구 | PMID/DOI, SPL set ID·절 번호 |

9개 온라인 출처에는 라벨의 원저 재인용과 PGx 요약의 원논문 중복이 포함된다. 사람 단백질을 표적으로 쓴 assay와 사람을 대상으로 한 연구를 구분한다. 염과 유리염기, 복합체와 구성 단백질도 구분한다. UniProt의 원래 교차참조에서 버전 접미사를 제거한 Ensembl 안정 ID로 Open Targets의 질환 연관 기록을 연결했다. 단백질 11개에서 조회한 ID 12개 중 11개에서 연관 결과가 반환됐다. CYP2D6의 추가 ID는 미반환으로 기록했다. [단백질–질환 식별자 감사표](experiment/results/tables/protein_disease_identifier_links.csv)

## 3. 배점과 가산점을 위한 완료 기준

| 항목 | 제출할 증거 | 현재와 잔여 작업 |
|---|---|---|
| DB 다양성 20 | 출처별 질문·발췌 범위·사용 결과 | 출처별 커버리지와 역할 표 준비. DB 개수 자체를 성과로 주장하지 않음. |
| 서로 다른 정보 연결 20 | 구조→assay→단백질→경로/질환/문헌 연결과 실패 기록 | ID·외래키·염 형태·근거 유형 검증. 보고서 2절에 실제 ID와 원저를 잇는 경로 제시. |
| 시각화 20 | 원천 표가 명시된 matplotlib 그림 | 8종 중 5종을 보고서에 실었다. 출처 추적과 필터·출처 민감도 그림을 포함하며, 표 3개와 그림·캡션 배치를 최종 PDF 전 페이지에서 확인했다. |
| skill 재현성 20 | 고정 입력·실행 명령·핵심 결과 검증·실제 Solar Pro4 기록 | 분석 검사 147개, 추가 그림 검사 20개, 코드 테스트 105개, 보고서 검사 84개를 통과했다. [전체 실행 기록](report/github_full_generation_validation.json) |
| 가산점 20 | 정신질환 맥락 + 개인차 + 간결한 보고서 | OCD 근거 유형과 정신과 외래환자의 병용 PGx 자료를 구분했다. 초록과 결론에 자체 분석의 의미를 요약했다. 채택본은 11쪽, 참고문헌 포함 약 3,507단어다. |

이는 과제 요건을 충족하기 위한 계획이며 점수를 보장하지 않는다. [수업자료 점검](experiment/course_material_audit.md)에 강의별 필수 구분과 선택 도구를 정리했다.

## 4. 실행 순서와 재현

1. **완료:** 공지·수업자료 요건 점검, 원본 보존, 모호한 구조 표시, 여섯 후보 방향 비교.
2. **완료:** 선택 조회, 출처·원문 ID·날짜 보존, 정규화와 근거 검토.
3. **완료:** assay 필터·반례·출처 제외 민감도, PK 결과·질환·PGx 범위 구분, 그림 생성.
4. **완료:** 고정 데이터로 분석과 그림을 재생성하고 격리 오프라인 검증과 Solar 입력 해시를 확인했다.
5. **완료:** PowerShell OpenCode에서 두 독립 Solar Pro4 세션으로 영문 원고 전체를 생성했다. 본문·표·캡션을 원천과 대조하고 PDF 전 페이지를 검수했다. [독립 검증 결과](report/fresh_generation_review.md)
6. **남은 제출 작업**. 교수님 열람 방법을 정하고 과제를 제출한다. [일정과 완료 기준](PROJECT_SCHEDULE.md)

처음부터 새 보고서를 만드는 진입점은 아래와 같다. 설치, Upstage 키 전달, Windows와 OpenCode 버전 조건은 [재현 안내](REPRODUCING.md)를 먼저 따른다. 실행 결과는 새 작업 폴더에 저장되고 기존 제출 문서를 덮어쓰지 않는다.

```powershell
python experiment/regenerate_report.py --generate
```

모델 호출 없이 분석과 그림만 다시 만드는 명령은 다음과 같다.

```powershell
python experiment/run.py
python experiment/visualization_v2/run.py
```

검증 결과는 [verification.json](experiment/results/verification.json), 데이터에서 허용되는 핵심 주장은 [analysis_summary.json](experiment/results/analysis_summary.json)에 있다. 상세 실행과 한계는 [실험 안내](experiment/README.md), 모델·분량 검수는 [보고서 안내](report/README.md)를 따른다.

현재 엄격한 정량 필터에서는 50행이 남고 여러 약물을 각각 시험한 결과를 동일 조건으로 비교할 수 있는 assay 맥락은 0개다. AC50까지 포함하면 1개가 생긴다. 이는 병용시험의 존재 여부를 검색한 결과가 아니다. 공유 표적 수를 혼합독성이나 상승작용의 점수로 바꾸지 않으며, 직접 병용 PK 관찰과 기전 가설의 범위를 구분한다.

## 환경과 남은 확인

비공개 GitHub에서 검증 커밋 `d504c37`의 ZIP을 내려받아 파일 237개를 대조했다. 새 가상환경에 고정 패키지 23개를 설치하고 OpenCode 2.1.0의 새 Solar Pro4 세션에서 11쪽 PDF와 DOCX를 만들었다. 원천과 대조하고 PDF 전 페이지를 검수했다. [검증한 커밋](https://github.com/20251253-hub/data-mining-final-2026/tree/d504c372e5977f486ddfe22ae2669d5d5d92a690) · [전체 실행 기록](report/github_full_generation_validation.json)

다른 검증 실행은 고정 패키지 23개를 설치해 검증했던 가상환경을 재사용하고 빈 프로젝트와 새 Solar Pro4 세션을 만들었다. 입력 79개와 분석 CSV 24개, 그림 파일 16개, 검증 기록과 모델 입력 파일 6개의 해시가 일치했다. 두 원고의 핵심 결론을 각각 원천과 대조했다. 검증은 같은 Windows x64 컴퓨터에서 진행했다. 새 원고 생성에는 실행자의 Upstage API 접근이 필요하다. 두 원고의 문장은 다르게 생성됐으며 이후 실행에서 문장과 페이지 배치가 달라질 수 있다. [독립 검증 결과](report/fresh_generation_review.md)

이전 `c3252f1` 검증은 실제 GitHub ZIP에서 모델 호출 없이 분석·그림·입력을 재생성한 기록이다. [이전 다운로드 검증](report/github_publication_validation.json)

채택본의 저장 원고도 다시 조판했다. CSV 24개와 그림 파일 16개, DOCX 해시와 PDF 11쪽의 페이지별 추출 텍스트가 일치했다. 이 재조판에는 모델 호출이 없었다. [저장본 재현 결과](report/reproduction_validation.json)

[출처별 재사용 기록](data/SOURCES_AND_REUSE.md)
