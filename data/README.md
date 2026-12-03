# 데이터와 출처

수업 제공 INCB 목록을 출발점으로, 후보 물질의 식별에 필요한 구조 정보와 선택한 표적·경로·병용 연구의 공개 발췌본을 저장했다. 각 표의 행 수는 해당 유형의 기록 수다. 물질·표적에 자료가 많이 연결되더라도 병용 위험이나 근거의 강도를 그 수로 순위화할 수 없다.

## 파일 구성

| 위치 | 내용과 범위 |
| --- | --- |
| [processed/incb_records.csv](processed/incb_records.csv) | Yellow 197행, Green 176행. 두 시트의 등재 행 373개를 원문 표기, Schedule, IDS, 엑셀 행과 PDF 페이지, CID 및 검토 상태와 함께 보존했다. |
| [processed/selected_compounds.csv](processed/selected_compounds.csv) | 목록 기준점 6개와 외부 정신과 약물 파트너 fluvoxamine 1개. `role`과 `entity_key`로 분석상 역할을 기록했다. |
| `processed/public_*.csv` | 표 12개, 총 1,837행. 범위·열·페이지 수와 조회 공백은 [공개 조회 요약](provenance/public_retrieval_summary.json)에 기록했다. |
| [processed/literature_metadata.csv](processed/literature_metadata.csv), [processed/clinpgx_annotations.csv](processed/clinpgx_annotations.csv), [processed/cpic_pairs.csv](processed/cpic_pairs.csv) | 선별 문헌 서지 정보 14행, 약물–유전자 요약 주석 3행, 제한된 약물 범위의 CPIC 추적 쌍 12행. |
| [curated/candidate_screen.csv](curated/candidate_screen.csv), [curated/clinical_evidence.csv](curated/clinical_evidence.csv) | 6개 후보의 채택·보류 이유와 한계, 출처에서 확인한 근거 17행. 출처에서 확인한 범위는 `review_scope`에 남겼다. |
| [curated/clinical_measurements.csv](curated/clinical_measurements.csv), [curated/mechanistic_edges.csv](curated/mechanistic_edges.csv) | 같은 연구에서 보고된 diazepam PK 집단 평균 2행, 출처·종·관계 유형이 있는 기전 연결 6행. |
| `raw/public/`, [provenance/public_requests.jsonl](provenance/public_requests.jsonl) | 실제 공개 API 응답 31개와 요청 조건, UTC 조회일, 상태, 로컬 파일과 SHA-256. 표의 `source_request`에서 해당 요청을 찾을 수 있다. |
| `source/`, `raw/support/` | 수업 원본 사본 및 보조 조회 응답을 보관하는 로컬 폴더. Git 제외 대상이다. [수업 원본 목록과 해시](provenance/input_manifest.csv), [보조 조회 기록](provenance/support_requests.jsonl)으로 위치를 추적한다. |

## 출처와 추출 범위

373개 목록 행에서 질문에 맞는 여섯 INCB 물질을 의도적으로 좁히고 외부 fluvoxamine을 추가했다. 전체 목록의 위험도 순위를 계산한 분석은 아니다. [데이터 선정 방법과 검색 범위](SELECTION_METHOD.md)에 후보 선정 이유, 제한한 유전자·질환·문헌 범위 및 원자료 재정규화 검사를 정리했다.

| 출처 | 이 분석에서 사용한 정보 |
| --- | --- |
| [INCB Yellow List](https://www.incb.org/incb/en/narcotic-drugs/Yellowlist/yellow-list.html), [Green List](https://www.incb.org/incb/en/psychotropics/green-list.html) | 과제 배포본 Yellow 65판과 Green 36판. 대조표의 엑셀 시트·행과 원문 PDF 페이지로 물질을 확인했다. |
| [PubChem PUG REST](https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest) | 선별 물질과 fluvoxamine maleate를 포함한 구조 8개. CID, 전체 InChIKey, SMILES, CAS 동의어를 확인했다. |
| [ChEMBL API](https://www.ebi.ac.uk/chembl/api/data/docs) | 릴리스 37에서 정확히 매핑한 물질 형태 4개, 기전 3행, 사람 표적을 대상으로 한 결합·기능 활성 기록 820행. 대응 assay 373개, 문헌 61개 및 180개 표적의 구성 성분 목록 224행. |
| [UniProt API](https://www.uniprot.org/help/api_queries), [Reactome Content Service](https://reactome.org/ContentService/) | 검토된 사람 단백질 11개의 accession 및 유전자 식별자. 그중 5개 단백질을 조회하여 얻은 경로 매핑 19행. |
| [Open Targets Platform API](https://platform-docs.opentargets.org/data-access/graphql-api) | 강박장애 `MONDO_0008114`의 질환 레코드 1행, 직접 표적 연관 11행, 직접 근거 302행. 소스 점수, 근거 유형 및 출처를 보존했다. |
| [PubMed](https://pubmed.ncbi.nlm.nih.gov/), [DailyMed fluvoxamine 라벨](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae) | 선별 연구의 PMID·DOI·서지 및 라벨 절을 확인했다. 근거 표에는 확인한 사실을 요약하고 초록 전문과 라벨 원시 XML은 로컬에 보관했다. |
| [ClinPGx API](https://api.clinpgx.org/openapi.json), [CPIC 데이터 설명](https://github.com/cpicpgx/cpic-data/wiki#pair) | diazepam/CYP2C19, lorazepam/UGT2B15, fluvoxamine/CYP2D6 요약 주석과 추적 약물–유전자 쌍의 지침 상태. 원 연구·요약 주석·지침은 근거 유형이 다르다. |

공개 API 발췌본을 재사용할 때는 각 출처와 원 데이터 제공자의 이용·인용 조건을 확인한다. 저장소에 포함되는 선별 CSV와 공개 응답에도 해당 출처의 조건이 적용된다. 수업 XLSX·PDF, 원 논문과 초록 전문, 보조 원시 응답은 Git 공개 대상에서 제외했다.

## 연결 키와 해석

- **화합물.** 목록 행은 `source_sheet`와 `source_row`로 추적하고 IDS·Schedule·원문 페이지를 함께 확인한다. INCB 목록의 식물, 혼합물, 중복 등재 및 통계 행을 유지했다. PM 017의 입체 조건과 PT 002의 다중 이성질체 문제는 미확정으로 남겼다. 선별 물질의 구조 일치와 조회일은 [identity_audit.csv](../experiment/results/tables/identity_audit.csv)에 있다. ChEMBL–PubChem 연결은 전체 InChIKey로 검증했다. Fluvoxamine의 원형과 maleate에는 서로 다른 CID와 원본 ChEMBL ID를 남기고, 집계 시에만 ChEMBL의 parent 연결을 적용했다.
- **Assay.** `molecule_chembl_id`, `assay_chembl_id`, `target_chembl_id`, `document_chembl_id`로 원본 형태, 실험 조건, 표적 및 문헌을 연결한다. 사람 표적과 실험계의 종은 별도 열이다. 원시 `value`·`units`·`relation`과 표준값·단위·관계, 검열 기호, 활성 주석 및 품질 플래그를 보존했다.
- **표적과 경로.** ChEMBL 표적 복합체와 구성 단백질을 별도로 기록한다. 구성 성분의 UniProt accession으로 검토된 단백질을 찾고 accession을 Reactome 매핑에 연결한다. Open Targets에는 질환 근거를 조회한 표적의 Ensembl 유전자 ID를 보존했다. 단백질 복합체에 대한 약리 기전, 대사·억제, 경로 소속, 질환 연관은 각각 다른 관계다.
- **연구.** 후보·기전·측정 표에서 `evidence_id`로 근거와 PMID·DOI·라벨 절을 찾는다. 같은 원 연구의 라벨 재인용은 `independence_group`으로 묶었다. 참여자 개별값과 신뢰구간을 추정하지 않았다. PK 집단 평균, 약물별 유전형 근거, 병용 상황에서 관찰한 유전형 자료, 임상 이상반응 자료는 서로 다른 평가변수로 해석한다.
