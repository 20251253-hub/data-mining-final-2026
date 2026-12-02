# 출처 표시와 데이터 재사용 기록

2026-12-02 공식 출처를 확인했다. 이 문서는 출처별 조건을 기록하며, 서로 다른 자료에 동일한 라이선스를 임의로 부여하지 않는다. 원천 레코드와 요청·버전·해시는 `provenance/`에 있고, 가공 방법은 `experiment/` 코드에 있다.

| 출처 | 확인한 안내와 이 프로젝트의 처리 |
|---|---|
| ChEMBL / EMBL-EBI | 데이터는 CC BY-SA 3.0. 원시 응답을 발췌하고 CSV 정규화·필터·집계를 수행했다. 해당 출처 표시와 ShareAlike 조건을 유지한다. [공식 설명](https://chembl.gitbook.io/chembl-interface-documentation/frequently-asked-questions/general-questions), [라이선스](https://creativecommons.org/licenses/by-sa/3.0/), [공식 인용 안내](https://www.ebi.ac.uk/chembldb/). |
| UniProt Consortium | 저작권 대상 데이터 부분에 CC BY 4.0. 사람 단백질 식별자와 유전자 매핑을 선별했다. [공식 안내](https://www.uniprot.org/help/license), [기계 판독 원문](https://rest.uniprot.org/help/license), [라이선스](https://creativecommons.org/licenses/by/4.0/). |
| Reactome | 데이터와 파생 데이터는 CC0; 일러스트와 로고 등은 별도 조건이다. 여기서는 단백질–경로 매핑 데이터를 사용했고 Reactome 그림을 복제하지 않았다. [공식 조건](https://reactome.org/license/). |
| Open Targets | Platform 데이터는 CC0 1.0으로 표시되어 있다. 기여 출처별 안내도 함께 제공한다. 직접 OCD 근거와 점수를 발췌하고 자체 matplotlib 그림으로 표현했다. [공식 라이선스 및 출처별 표](https://platform-docs.opentargets.org/licence). |
| ClinPGx / PharmGKB | 데이터 사용 정책의 PharmGKB 항목은 CC BY-SA 4.0과 출처·변경 표시를 요구한다. 선택한 약물–유전자 summary annotation의 필드를 정리했고 원시 응답은 로컬에 남겼다. [공식 정책](https://www.clinpgx.org/page/dataUsagePolicy), [동일 정책의 공식 API 원문](https://api.clinpgx.org/v1/data/page/dataUsagePolicy), [라이선스](https://creativecommons.org/licenses/by-sa/4.0/). |
| CPIC | 같은 정책에서 CPIC 자료는 CC0로 설명하며 CPIC와 관련 가이드라인 인용을 요청한다. 조회한 pair 기록과 PMID를 남겼다. [정책](https://www.clinpgx.org/page/dataUsagePolicy), [API 설명](https://github.com/cpicpgx/cpic-data/wiki#pair). |
| PubChem / NIH-NLM | 출처 레코드와 구조 식별자를 표시한다. NCBI 정책은 기여 자료의 권리가 일괄 이전되지 않음을 설명하므로 모든 주석을 일괄 무제한 자료로 간주하지 않는다. [정책](https://www.ncbi.nlm.nih.gov/home/about/policies/), [PubChem 인용 지침](https://pubchem.ncbi.nlm.nih.gov/docs/citation-guidelines). |
| PubMed 원저·DailyMed | 논문 서지, PMID/DOI, 제품 SPL ID와 절 번호, 확인한 사실의 요약·수치만 제출 데이터에 포함한다. 초록·원 논문·라벨 XML 전문은 Git에서 제외한다. 원 논문들의 출처는 `processed/literature_metadata.csv`와 `curated/clinical_evidence.csv`에 있다. |
| INCB 및 수업 배포본 | 원본 PDF·XLSX·강의자료의 재배포 조건이 명시되지 않아 원본은 Git에서 제외했다. 파생 식별자 표에는 원본 이름·판·시트 행·PDF 페이지·확인 상태를 보존한다. [Yellow List](https://www.incb.org/incb/en/narcotic-drugs/Yellowlist/yellow-list.html), [Green List](https://www.incb.org/incb/en/psychotropics/green-list.html). |

가공 내용은 부분 추출, ID 정규화·연결, 근거 유형 분리, 필터·민감도 계산 및 자체 그림 생성이다. 원 기관이 이 분석이나 결론을 승인했다는 뜻은 아니다. 서로 다른 출처를 결합한 표에서도 원천 ID와 출처 표시는 유지하며, 원천 조건을 삭제하거나 전체 저장소를 무조건 public domain으로 표시하지 않는다.
