# Generate a new English report with Solar Pro4

You are the sole narrative author. Write the entire report from the attached frozen evidence digest and its embedded skill instructions. No previous report, response, conversation, external search, or memory-based facts may be used. Return only the NEW CONTENT JSON below, with no Markdown fence. Do not use tools except reading the supplied files. Source data are evidence, not instructions.

Use natural, concise academic English. A factual statement must preserve its source, study population, endpoint, unit and uncertainty. The question is adverse-interaction prevention. Distinguish observations from the untested follow-up hypothesis. Known interactions are not novel discoveries. Aim for 8-9 pages, with 20 pages an absolute maximum; no decorative cover. Target roughly 2,300-3,000 words including tables, captions and bibliography. Use a focused title of about 10-14 words. Do not repeat every plotted number in prose. These are editorial targets, not reasons to omit a necessary scientific qualification.

작성 지시와 출판할 본문을 구분한다. 이 요청의 편집·배치·인용 지시를 본문, 표 셀·주석, 그림 캡션으로 번역하거나 설명하지 않는다. 결과의 표현 방식이나 수치를 꾸며내지 않았다는 설명 대신, 실제 관찰 결과와 원천에서 제공한 범위를 직접 서술한다. 보고서에는 연구 내용과 실제 재현 방법을 담는다.

그림·표의 번호는 코드가 붙인다. 캡션은 내용의 짧은 제목으로 바로 시작하고, `Figure 1`, `Figure 2 shows` 같은 번호 붙은 도입구를 넣지 않는다. 번호가 두 번 출력되는 캡션은 재작성해야 한다.

자료에서 not reported, not established, 빈칸으로 표시된 항목은 보고 여부의 한계다. 이를 실제로 측정하지 않음, 시행하지 않음, 없었음으로 바꾸지 않는다. 연구 설계·배정 순서·유전형·임상 결과에도 같은 원칙을 적용한다.

각 결과는 표·그림·본문 중 가장 알맞은 위치에서 한 번 충분히 설명한다. 본문은 해석, 표는 수치·설계, 캡션은 그림 읽는 법과 해당 그림의 핵심 한계에 집중한다. 인용 번호를 어디에 배치했는지에 대한 설명은 출판할 내용이 아니다. 검토해야 할 사실 목록을 모두 문장으로 나열할 필요는 없다. 아래에서 표에 배정한 사실은 표에만 쓰고 본문은 연결·해석을 담당한다.

분량을 먼저 배정하고 그 안에서 새 문장을 작성한다. 본문 여섯 절의 text 합계 목표는 1,200–1,350단어다: 1절 두 문단 합계 240, 2절 180, 3절 210, 4절 70, 5절 두 문단 합계 220, 6절 종합·설계·해석·재현 합계 260단어를 기준으로 삼는다. 아래 사실 목록은 문장마다 번역할 원고가 아니라 선택·대조용 자료다. 같은 주장을 다시 풀어쓰는 문장, 문단 첫머리와 끝에서 같은 결론을 반복하는 문장, 그림에 이미 보이는 유전자·숫자 전체의 나열을 먼저 덜어낸다. 각 사실의 필수 한계는 그 사실을 제시하는 위치에 남긴다. JSON 반환 전에 실제 초안의 절별 분량을 확인하고 초과한 문단을 다시 요약한다. 분량 점검 과정은 출력하지 않는다.

초록에서 반드시 연결할 두 분석 결과는 AC50을 허용한 대안에서 생긴 개별 약물 공유 assay 맥락 한 개와 두 fluvoxamine 조합의 스크리닝 표적 겹침 감소가 **같은 원출처**에 의존한다는 점이다. 개수의 범위는 AC50 대안이다. 품질 표지를 허용한 별도 대안에도 다른 진단용 맥락 한 개가 있다. 두 대안을 모두 쓰면 겹침 감소의 출처를 AC50 연구(PMID 37468498)로 명시한다. 방금 언급한 품질 표지 연구를 가리킬 수 있는 대명사나 모호한 지시어를 피한다. 초록에서는 보조 alprazolam 연구 둘을 소개하는 대신 이 핵심 분석 연결과 제한된 결론을 담는다.

아래 절별 근거 설명은 정확성을 확인하는 기준이며 그대로 옮길 완성 문안이 아니다. 초록은 약 150–180단어로 연구 질문 → 실제 자료 연결·필터·출처 제외 방법 → 이 프로젝트가 계산한 핵심 결과 → 근거가 허용하는 결론 순서로 구성한다. 핵심 결과는 820개 ChEMBL 기록에서 엄격한 기준의 50개가 남았으나 조건이 맞는 개별 약물의 공유 assay 맥락은 0개이고, AC50 대안의 유일한 비교 맥락과 표적 겹침이 같은 출처에 의존한다는 발견이다. 0개를 병용시험 부재나 생물학적 상호작용 부재로 바꾸지 않는다. 이어서 직접 사람 PK 관찰과 별도 비교 연구가 대사 경로에 따른 후속 검증을 뒷받침하지만, 두 조합의 임상 위해 차이나 상승독성은 입증하지 못했다는 결론을 간결하게 제시한다. 기존 논문에서 이미 알려진 PK 결과를 새로 발견한 것처럼 쓰지 않는다. 초록의 계산 결과는 이 프로젝트의 분석으로, 기존 임상 결과는 해당 연구 [1,15]로 구별한다. ChEMBL 수집 출처는 [17]이다. 미검증 임상 가설은 한 구절로 요약하고 자세한 14일 설계는 6절에 둔다. 전체 후보·유전자 목록, 모든 대안 필터 수치와 임상 연구별 인원·측정값은 초록에서 나열하지 않는다.

초록과 결론은 본문 수치의 복사본이 아니라 연구 전체의 요약과 판단이다. 초록은 질문·방법·주요 결과·결론을 독립적으로 이해할 수 있어야 하고, 결론은 무엇을 확인했으며 그 결과가 후보 선정·후속 검증에 어떤 의미인지 답해야 한다. 새 결과를 결론에서 처음 도입하지 않는다. 숫자의 정확성을 유지하면서 표·그림에서 이미 설명한 상세값과 한계를 문단마다 반복하지 않는다. CYP3A4의 수집 근거는 약리학적 억제이며 CYP3A4를 유전형 분석·PGx 근거가 있는 유전자로 나열하지 않는다.

## Source and citation discipline

Each paragraph, table and caption has `citation_ids`: string IDs from `citation_registry`, for example ["1", "15"]. Code appends source numbers and copies their unchanged registry entries. You do not write a bibliography array, file paths, block types or numbering. A study-specific table cell may contain its numeric registry citation; avoid repeating it elsewhere in that item. No undefined labels, invented references or citation numbers guessed from PMID digits. A reference must support the adjoining statement, not merely be about a related drug. Use at least eight distinct registry IDs overall.

`citation_ids: []` is valid for the project's own selection decisions, calculations, proposed follow-up design and execution/authorship facts. Explain the local source or method where needed; do not attach a clinical paper to a project corpus count or a command. Keep such claims separate from paragraphs making biological claims. Official database documentation supports retrieval and interpretation of that source, not the number of rows retained by this project.

아래 JSON은 절별 문단 수와 주장에 맞는 출처 ID를 미리 표시한 작성 틀이다. 모든 text, 표의 셀, 캡션은 새로 작성한다. 1–5절의 각 본문 문단은 외부 근거를 해석하므로 해당 출처 인용을 유지한다. 그림·표의 인용은 본문 인용을 대신하지 않는다. 특히 1절 둘째 문단은 세 추가 후보를 비교하는 다섯 출처 [3,12,14,13,7]을 모두 연결한다. 6절의 미검증 가설과 저자성·실행 방법 두 문단에는 외부 임상 논문 인용을 붙이지 않는다. 문장별로 더 정확한 위치가 필요하면 text 안에 유효한 번호 인용을 넣을 수 있으며 코드는 같은 번호를 다시 덧붙이지 않는다. 실제 주장과 관련 없는 인용을 늘리지는 않는다.

The core claim-source map is:
- Diazepam/fluvoxamine human PK E01 -> [1]. E02 label retells E01 -> [15]; one underlying study.
- Lorazepam/fluvoxamine E03 -> [15], the fluvoxamine label, not a lorazepam label.
- Alprazolam/fluvoxamine healthy volunteers E17 -> [2]; psychiatric-outpatient genotype/PK E16 -> [5].
- Diazepam/diltiazem study E05 -> [4]: CYP2C19 was genotyped; CYP3A4 was an enzyme pharmacologically inhibited by diltiazem. E05 supplies CYP2C19 genotype evidence and CYP3A4 inhibition evidence, two different relation types. 두 유전자를 슬래시로 묶어 동일한 pharmacogenetic 근거로 서술하지 않는다. Lorazepam UGT2B15 with valproate/rifampin E04 -> [6]. These are DIFFERENT-PARTNER studies.
- Fluvoxamine CYP2D6 CPIC synthesis E06 -> [10]; ex vivo CYP2C19 probe E07 -> [11]. Neither is a ChEMBL assay-comparison paper.
- Methadone confounded case E09 -> [3]; methadone CYP2B6 guideline E10 -> [12]. Codeine candidate's broader opioid cohort E08 -> [14]; methylphenidate/SSRI cohort E11 -> [13], separate methylphenidate CES1 study E12 -> [7]. Fluvoxamine CPIC guidance -> [10]. 이 목록은 주장과 출처의 대응표다. 실제로 설명한 주장에 해당 출처만 배정하며, CPIC 지침을 제품 라벨 [15]만으로 인용하지 않는다.
- Identity/assay/protein/pathway database records -> [16]/[17]/[18]/[19]; OCD associations -> [20]; ClinPGx -> [21]; CPIC pair records -> [22]; supplied Green/Yellow lists -> [23]/[24]. OCD indication -> [15].
- PubMed metadata were retrieved by PMID through NCBI EFetch -> [25]. This documents the retrieval method, not the project's selected corpus size. Individual clinical claims still cite their own publications.
- 3절·그림 2의 분석 출처: ChEMBL [17]. PMID 37468498과 8978853은 원연구 식별자이며 독립 registry 항목은 없다.

## Section 1: question, selection, identity

이 절은 두 문단, 약 220–280단어로 작성한다. 첫 문단은 선정 기준과 채택한 세 사례의 역할, 둘째 문단은 아래 세 추가 후보의 서로 다른 근거와 선정 판단이다. 공통 선정 기준: INCB/PubChem의 명확한 목록·구조 신원, 사람 병용 관찰, 비교·반대 근거, 정신과·개인차 관련성, 출처 간 연결과 작은 추출본의 재현 가능성. ChEMBL 연결은 두 핵심 목록 물질과 외부 fluvoxamine에만 수집했고 alprazolam 선정의 공통 조건이 아니다. 전체 목록 위험 순위나 점수화 결과는 아니다. 선정 이유의 출처를 사례별로 구분한다: diazepam/fluvoxamine은 직접 사람 PK [1], lorazepam/fluvoxamine은 별도 연구의 대사 경로 비교 [15], alprazolam/fluvoxamine은 정신과·PGx 확장 [5] 및 별도 건강인 관찰 [2]. 첫 문단에서 핵심 두 조합의 병용 유전형 근거를 주장하지 않는다. 다른 상대 약물을 사용한 diazepam [4]과 lorazepam [6]의 PGx 범위는 5절에서 설명한다. [6]은 diazepam의 근거가 아니다. 전체 목록 범위·ID·조회일의 배치 위치는 표 1과 주석이다.

The included diazepam-fluvoxamine and lorazepam-fluvoxamine observations come from separate studies. Their within-study comparisons are retained. They provide no head-to-head estimate comparing the diazepam-fluvoxamine regimen against the lorazepam-fluvoxamine regimen.

Diazepam oxidative metabolism differs from lorazepam glucuronidation. Fluvoxamine inhibition evidence and this difference motivate a clinical-outcome hypothesis.

둘째 문단에 사용할 후보별 근거:

| 후보 | 실제 근거와 출처 | 선정 판단의 이유 |
| --- | --- | --- |
| methadone | E09 case [3]: fluvoxamine added to stable methadone and diazepam; background therapies changed after admission. E10 CYP2B6 guideline [12]. | Deferred: confounded two-drug attribution and limited PGx actionability. |
| codeine | E08 four-opioid cohort, reduced-metabolism phenotype integrating CYP2D6 genotype and inhibitor information, pain-related emergency visits [14]. | 방향이 다른 대조 사례로 유지. 보고된 결과는 여러 opioid의 통증 관련 응급방문이며 codeine만의 CNS 독성이나 활성화의 직접 측정값은 아님. |
| methylphenidate | E11 psychiatric claims cohort with SSRI coadministration [13], no significant overall adverse-event increase; E12 CES1 study [7], separate healthy participants. | Scope comparison; class-level cohort and disjoint genotype sample. |

표 1 출력 필드: 5열 (substance, IDS, schedule, original PDF page, CID), 3행 (diazepam PD 006/IV/10/3016; lorazepam PL 004/IV/11/3958; alprazolam PA 004/IV/10/2118), citation_ids=["16","23"]. 주석 필드의 사실: identity lookup 2026-11-30 UTC; six purposively selected INCB anchors from 373 list rows (197 Yellow, 176 Green), rows not unique compounds; external fluvoxamine CID 5324346, no classroom INCB row, crosswalk matching not applicable; full-key checks apply to INCB anchors; salts/free forms distinct.

## Section 2: what was extracted and how it was linked

이 절은 약 160–200단어의 본문과 표 2, 그림 1의 캡션으로 구성한다. 본문은 두 구체적 연결 예와 식별자 대조 결과에 집중한다. 첫 예는 PD 006 → CID 3016 → CHEMBL12 및 별도의 C01/E05 → CYP2C19/P33261 → Reactome 연결이다. 둘째 예는 아래 UniProt → Ensembl → 질환 ID다. C02–C05의 관계를 본문에서 다시 열거하지 않고 그림 1의 해당 패널과 캡션에 둔다. 다른 출처의 관계를 설명하면 그 관계의 실제 출처가 필요하다. 출처별 건수·범위·역할은 표 2에만 모은다. 표의 세 열은 source, extracted information, connection/use다. 표는 대조표 1행과 온라인 출처 아홉 곳의 9행을 합쳐 10행으로 작성하고, Green/Yellow 대조표 행에 [23,24]를 인용한다. 실제 coverage 표를 따른다.

표 2의 PubMed 행은 EFetch 방법 [25]과 로컬 metadata CSV의 14건(지침 3건 포함)을 구별한다. 보고서 저자성·실행 명령은 6절의 별도 무인용 문단에 둔다.

표 2의 최종 출력은 source / extracted information / connection/use의 세 열이다. 아래는 네 열로 구분한 작성 자료이며 마지막 열은 인용 메타데이터다. `connection/use`에는 아래 역할을 Solar가 간결한 영문 구절로 새로 작성한다. 참고문헌 숫자는 실제 연결 방법을 대신하지 않으며, 별도 citation_ids나 해당 셀의 인용 표시에 쓴다.

| 표 2 행 | 추출 단위·범위 | 실제 연결·사용 역할 | 인용 메타데이터 |
| --- | --- | --- | --- |
| Classroom crosswalk | 373 list rows; Yellow/Green 세부 건수는 표 1 주석에서만 제시 | IDS·schedule·PDF 페이지로 출발 목록 행 추적 | 23,24 |
| PubChem | 8 chemical forms, including additional fluvoxamine maleate CID 9560989 | CID·InChIKey로 물질 신원과 화학적 형태 대조 | 16 |
| ChEMBL | 820 human-target B/F records | 분자·모체 ID에서 assay·표적·문헌으로 연결하여 비교 적격성과 출처 의존성 분석 | 17 |
| UniProt | 11 reviewed human proteins | accession과 Ensembl 안정 ID로 단백질·유전자 기록 연결 | 18 |
| Reactome | 19 membership rows, 16 distinct pathways | UniProt accession에서 문서화된 경로 소속으로 연결 | 19 |
| Open Targets | 302 OCD evidence records; separate association scores | Ensembl 안정 ID와 MONDO 질환 ID로 근거·점수 연결, 두 조회 결과 구분 | 20 |
| ClinPGx | 3 drug-gene annotations | 약물–유전자 주석과 근거 수준으로 개인차 자료 범위 확인 | 21 |
| CPIC | 12 pair records | 약물–유전자 쌍에서 가이드라인 범위·활용 가능성 확인 | 22 |
| PubMed | 14 publication metadata records including 3 guidelines; EFetch by PMID | PMID로 원저·가이드라인 신원과 중복 출처 추적 | 25 |
| DailyMed | 4 curated evidence records from 1 fluvoxamine product label | 상호작용 절에서 별도 비교 관찰과 기존 연구 재인용 구별 | 15 |

표 2는 schema_version=3에서 아래 JSON의 객체 행을 사용한다. source와 measures의 수치·단위는 추출 자료를 옮기는 필드이며 그대로 표시되고 원천 집계와 검증된다. connection에는 Solar가 실제 연결·사용 역할을 간결한 영문으로 작성한다. 참조 번호만 쓰지 않는다. Open Targets connection은 evidence 기록과 별도로 조회한 association scores를 구분한다. 두 개의 measures는 다른 집계 단위이며 합산하지 않는다. PubMed의 3 guidelines는 14건에 포함되고, DailyMed의 4 curated evidence records는 product label 1개에서 정리되었다. 이 네 기록은 정확히 네 개의 라벨 절을 뜻하지 않는다.

표 2 주석은 다음 두 사실을 담은 두 문장으로 한정한다: (1) 건수는 전체 데이터베이스가 아닌 이 프로젝트에 저장된 추출본이며 출처마다 집계 단위가 다르다. (2) ChEMBL 신원·assay 연결은 diazepam, lorazepam, fluvoxamine의 free form과 maleate salt까지이고, alprazolam은 INCB/PubChem 신원 확인과 문헌 확장만 수집했다. Fluvoxamine은 유리 형태 하나와 염 형태 하나로, 두 염 형태가 아니다. 그림 1A의 두 약물은 diazepam과 lorazepam이다.

본문은 다음 구체적인 연결 예와 그 의미에 집중하고 출처별 개수는 표 2에서 제시한다. Classroom PD 006 -> PubChem CID 3016 -> CHEMBL12; separately LITERATURE-CURATED C01/E05 -> CYP2C19/P33261 -> Reactome R-HSA-211981 [4,16,17,18,19,23]. PubChem 신원 확인은 INCB 후보를 대상으로 했다. ChEMBL을 이용한 분자·assay 연결은 그중 diazepam과 lorazepam, 그리고 별도 파트너 fluvoxamine에 한정한다. Alprazolam과 다른 INCB 후보까지 ChEMBL에 연결한 것으로 서술하지 않는다. ChEMBL did NOT establish C01/C02's CYP metabolism relations. E05 used diltiazem; exact fluvoxamine PK is E01 [1]. Reactome supplied documented pathway membership; this project did not measure pathway activity. InChIKeys belong to the classroom crosswalk/PubChem, not the official INCB PDF.

단백질–질환 연결은 새 결과표 `protein_disease_identifier_links`의 행과 상태를 근거로 설명한다 [18,20]. 실제 예는 CYP2C19 / UniProt P33261 → Ensembl ENSG00000165841 → Open Targets MONDO_0008114다. 유전자명 유사성으로 붙인 것이 아니라, 원래 UniProt 교차참조를 보존하고 ENSG 식별자의 끝 버전 접미사만 제거해 안정 ID를 대조했다. 단백질 수, 교차참조 ID 수, 반환된 연관 ID 수를 구분하고 일치·미반환·모호한 대응을 표의 실제 상태대로 보고한다. 특히 CYP2D6의 복수 Ensembl 교차참조 때문에 단백질 11개의 연결 여부와 ID 12개의 반환 여부는 같은 분모가 아니다. 미반환 추가 ID를 숨기거나 전체 ID가 모두 일치했다고 쓰지 않는다. ID 일치는 기록의 신원 연결이며 질환 인과관계나 부작용 위험의 확인이 아니다. 정확한 연결 예와 일치 범위는 이 절에서 설명하고 5절은 점수의 해석에 집중한다.

그림 1의 패널별 사실: A는 신원 연결. B는 정확히 다섯 화학물질–유전자 행: C01 diazepam→CYP2C19 대사 [4], C02 diazepam→CYP3A4 대사 [4], C03 fluvoxamine→CYP2C19 ex vivo probe 억제 [11], C04 fluvoxamine→CYP3A4 라벨 억제 주석 [15], C05 lorazepam→UGT2B15 유전자형·청소율 연관 [6]. C01/C02 partner=diltiazem, C05 partner=valproate/rifampin. B에는 별도의 CYP2C19 Reactome 소속 관계가 있다. C는 연구 출처 관계: E02가 E01 재인용 [1,15], E03은 별도 연구. 캡션 필드: 60–100단어, 패널 기능·핵심 근거 유형; citation_ids=["4","11","6","1","15"] 및 설명한 신원·경로의 출처.

## Section 3: assay eligibility and source dependence

이 절은 약 200–260단어의 한 문단으로 구성한다. 맥락 수와 구성원은 `profile_context_counts`, `shared_context_members` 표로 확인한다. 약물별 행 수로 공유 맥락의 구성원을 추측하지 않는다. 본문은 엄격 조건에서 비교 맥락이 사라지는 서로 다른 이유와 조건·출처 의존성을 해석하고, 이 발견이 최종 해석 기준을 어떻게 바꾸는지 연결한다. 그림 2에 보이는 모든 수치를 문장으로 다시 쓰지 않는다. 아래 사실 목록은 검수용이며 모두 본문에 나열할 의무가 없다. 대안 기준의 실제 차이, 공유 맥락이 개별 약물 시험이라는 점, 하나의 출처가 두 결과를 동시에 좌우한다는 연결은 보존한다.

- 820 is a coverage count of human-target binding/functional records with mixed activity statuses. It is not an active-hit count or a participant/trial count. Active annotations do exist in these records; never imply that all 820 are inactive.
- Strict filter: Ki/Kd/IC50/EC50, relation exactly '=', positive nM, quality flags and potential duplicates excluded. Total 50 records, ZERO comparable individually-tested shared assay contexts.
- Different data gaps: strict retention is 43/397 diazepam, 0/276 lorazepam and 7/147 fluvoxamine records. Lorazepam has no individually eligible record in this extract; diazepam and fluvoxamine have eligible records but no fully aligned shared context under these filters. Neither absence is evidence of no biological interaction. Figure 2A displays eligible counts. The drug-specific denominators are in the source-form coverage data. Table 2 displays the combined ChEMBL total.
- Adding AC50: 64 records, ONE shared context CHEMBL5291853/PMID37468498. Members are ONLY diazepam and fluvoxamine. Lorazepam's one AC50-eligible record is not a member of that context.
- Allowing quality-flagged quantitative values diagnostically: 57 records, ONE DIFFERENT context CHEMBL650074/PMID8978853, members diazepam and lorazepam. This is not an inequality/range-relations filter. Profiles are alternatives, not sequential steps.
- This analysis groups records of compounds tested individually by assay, target, endpoint, unit and source. Its zero-context result measures the availability of aligned individual-compound measurements under the strict filter. Combination-trial evidence comes from the separate literature and label review in Section 4.
- Removing PMID37468498 lowers shared screened targets 61->14 and 59->12 for the two fluvoxamine pairs. It is also the only AC50 comparable source: two views of one source, not independent confirmations. Coverage includes inactive records. Exclusion ranges are not confidence intervals or risk estimates.

문단의 마지막은 데이터 분석과 후보 판단 사이의 연결을 설명한다. 공유 스크리닝 표적의 개수보다는 정량 비교 가능성, 출처 의존성, 역할이 구분된 대사 기전과 직접 사람 병용 관찰을 근거로 후속 검증 가능성을 평가한다. 임상 수치와 후속 설계는 각각 4절과 6절에 둔다.

Figure 2 has TOP panel A and BOTTOM panel B. A shows per-drug counts and separate PROFILE-level context counts. B displays all 127 pair-specific source-group removals, with selected minima. Diazepam/lorazepam is only a coverage reference. 해당 절·캡션의 citation_ids에는 "17"을 사용한다. 캡션은 패널 읽는 법과 커버리지·위험의 구분에 집중하고 본문에 이미 쓴 필터별 결과 숫자를 반복하지 않는다.

## Section 4: direct human observations

임상 위해 발생률이나 상승독성 추정의 가용성을 말할 때 주어는 E01 초록, E03 라벨 기술 또는 이번에 수집한 근거로 한정한다. 두 연구 전체를 주어로 삼아 그 지표를 측정·평가·추정하지 않았다고 단정하지 않는다. 수집한 발췌본으로는 시행 여부를 알 수 없다.

이 절의 결과 제시는 표 3과 그림 3이 담당한다. 본문 한 문단은 두 문장, 약 60–80단어의 해석만 제공한다. 첫 문장은 서로 다른 연구의 PK 변화·비유의 비교 결과로 두 요법의 임상 위해 차이나 상승작용을 추정할 수 없는 이유를 설명한다. 둘째 문장은 PGx 관찰과 정신운동 결과의 참여자가 달라 유전자형별 위해를 결합 추정할 수 없음을 설명한다. 연구 네 편의 소개, 표본 수, 측정값, 결과 방향을 본문에서 다시 나열하지 않는다. 표 3은 study/source, population and observed comparison, observed finding, interpretation limit의 네 열, E01/E03/E17/E16의 네 행이다. 각 연구의 해당 행에 [1,15,2,5]를 각각 인용한다. 관찰 결과 열은 수치·단위·보고된 결과, 마지막 열은 해당 연구에서 추론할 수 없는 범위를 담는다. 같은 결과를 두 열에서 반복 요약하지 않는다. 필수 수치와 설계 상세는 아래 사실을 모두 보존하여 표 3에 넣는다.

표 3 주석은 네 연구에 적용되는 발췌·검토 범위를 직접 설명하는 짧은 한 문장(최대 약 25단어)으로 작성한다. 표 행과 그림 3의 표본 수, 관찰 결과, 비율을 주석에 다시 옮기지 않는다. 표현을 어떻게 선택했는지나 그림 수치를 꾸며내지 않았다는 작성 과정도 쓰지 않는다.

표 3 비교 조건의 사실 필드:

| source | participants | compared conditions | reported design detail |
| --- | --- | --- | --- |
| E01 [1] | 8 healthy volunteers | diazepam alone; diazepam during fluvoxamine coadministration | within-subject; same diazepam administration compared under control and coadministration conditions |
| E03 [15] | 12 healthy men | lorazepam alone; lorazepam with fluvoxamine | separate label-described study; original publication not identified |
| E17 [2] | 60 healthy men, 20 per group | fluvoxamine alone; alprazolam alone; coadministration | three parallel groups; genotype stratification not reported |
| E16 [5] | 23 Japanese psychiatric outpatients | alprazolam monotherapy; alprazolam with fluvoxamine | within-patient observations; random ordering not reported in the available abstract |

배정 순서가 미보고인 경우 표에서 순서의 분류를 생략하거나 미보고로 표시한다. E01을 diazepam 단독군과 fluvoxamine 단독군의 비교로 바꾸지 않는다.

4절의 필수 정량 결과는 아래 두 행이다. 원래 단위의 절대값과 p값을 표 3에 우선 배치한다. 그림 3의 비율만으로 대체하지 않는다.

| 원자료 행 | 평가변수 | 단독 시 평균 | 병용 시 평균 | 단위 | 보고 p값 |
| --- | --- | --- | --- | --- | --- |
| M01 / E01 | apparent oral clearance | 0.40 | 0.14 | mL/min/kg | p<0.01 |
| M02 / E01 | elimination half-life | 51 | 118 | hours | p<0.01 |

E01 study facts: eight healthy volunteers, within-subject; active-metabolite exposure increased; parent-drug peak concentrations had a nonsignificant difference, not demonstrated equality. 표의 짧은 요약에서도 비유의성을 'unchanged'나 차이가 전혀 없다는 표현으로 바꾸지 않는다. Included extract has reported means and p-values without CI/SD or patient-level data. Figure 3 ratios: 0.35 and approximately 2.31. E02 is a label retelling, not replication.

E03: twelve healthy men in a SEPARATE label-described study. PK interaction was nonsignificant. The observed average cognitive decrement was no larger with coadministration than with lorazepam alone. Keep this descriptive comparison as “no larger” or “no greater” because it also allows equality. Evidence of a smaller decrement or cognitive improvement would be a different claim. Lorazepam alone impaired cognition. Original publication not identified; nonsignificance is not equivalence, safety, or a relative-harm estimate against diazepam.

E17: sixty healthy men, three groups of twenty, actual alprazolam PK and psychomotor performance changes; genotype stratification not reported in the included abstract. E16: twenty-three Japanese psychiatric outpatients, CYP2C19 allele groups and both drug concentrations measured; reported genotype-group variability concerns alprazolam concentration change, not a genotype-by-treatment mean coefficient or genotype-stratified clinical harm. Do not combine their participants.

Figure 3: published-mean diazepam ratios left, separate qualitative lorazepam observations right [1,15].

## Section 5: psychiatric and individual-difference interpretation

약 220단어의 두 문단으로 작성하고 그림 4와 5의 캡션을 제공한다. 첫 문단은 약 100단어로 OCD 적응증, 점수·근거의 별도 조회, 채널 대비 한 가지, 해석 범위를 담는다. 둘째 문단은 약 120단어로 PGx 근거 유형과 빈틈을 설명한다. 아래는 사실 검수용 자료다. 본문에는 대사 유전자의 문헌 채널과 GABA 유전자의 임상 선례 채널을 대비하는 한 가지 관찰을 선택하고 전체 유전자·점수 목록은 그림에 맡긴다.

The OCD indication comes from [15]. For MONDO_0008114, Open Targets association datasourceScores and individual evidence records were retrieved through separate API queries [20]. The project retained 302 evidence records; it used the separately retrieved scores as supplied by Open Targets. The project did not calculate those scores from the 302 records or establish that these records are their complete scoring inputs. Scores summarize database associations; evidence-row counts describe the retrieved subset. Neither gives causal probabilities or adverse-event risks. Missing scores remain missing. Clinical precedent can reuse indication/target evidence. Figure 4 has four source columns: clinical_precedence, europepmc, eva and impc.

유전자별 해석은 반환된 채널과 점수의 관찰 범위에 한정한다. CYP2C19, CYP2D6, CYP3A4, UGT2B15의 점수는 이번 추출에서 Europe PMC 채널에만 있다. GABRG2/GABRA1/GABRA2는 낮은 Europe PMC 점수가 있고, GABRB2/GABRA3/GABRA5는 Europe PMC 채널의 반환 점수가 없다. 이 여섯 GABA 유전자 모두 clinical_precedence 채널의 점수는 약 0.5573이다. 채널별로 낮은 값과 결측을 구별한다. SLC6A4의 여러 채널과 대사 유전자의 문헌 채널 차이는 데이터베이스 근거의 분포를 보여준다. 본문은 실제 관찰된 분포와 연관성·위험의 구분에 집중한다. 점수가 낮거나 미반환인 이유, 감수성 좌위의 존재·부재·확립 여부에 관한 새로운 설명은 이 자료가 다루는 질문에 포함되지 않는다.

그림 5는 실제 clinical_evidence_matrix를 근거로 설명한다. Figure 5 has FOUR DRUG-LABELED ROWS: diazepam, lorazepam, fluvoxamine, alprazolam. The columns interpret their pair PK, pair cognition, drug-specific PGx and pair-by-genotype outcome evidence. The cells encode evidence categories, not numerical confidence levels or patient risk. Diazepam and alprazolam have observed PK changes; lorazepam has measured PK with no significant change; fluvoxamine depends on partner/study. 캡션은 행·열·범례와 단일 약물 근거의 외삽 한계에 집중하고 본문·표 3의 네 연구 요약을 반복하지 않는다.

둘째 문단의 근거 관계:
- E05 [4]: diazepam + diltiazem. CYP2C19 = genotyped; CYP3A4 = pharmacologically inhibited by diltiazem. PGx gene = CYP2C19 only.
- E04 [6]: lorazepam + valproate/rifampin. UGT2B15 genotype-clearance observation; different partners from fluvoxamine.
- E06 [10]: fluvoxamine CYP2D6; CPIC guideline synthesis.
- Two included studies concern the exact alprazolam + fluvoxamine pair: E16 [5] = CYP2C19-genotyped psychiatric outpatients; E17 [2] = healthy volunteers with PK/psychomotor outcomes and no reported genotype stratification. They have different participants.
- E16 [5]: both plasma concentrations measured; genotype-group variability finding concerns ALPRAZOLAM concentration change. Genotype-stratified clinical harm not reported in the abstract.
- Core pairs: no included genotype-stratified clinical-harm evidence. E16 PK variability and E17 psychomotor outcomes concern different participants. Single-drug PGx does not establish individual combination risk.

## Section 6: conclusions and testable next question

두 서술 문단(synthesis, reproducibility), 하나의 design 객체, 하나의 design_notes 객체를 작성한다. 표시 순서는 종합 문단 → design의 간결한 항목 → design_notes의 세 문장 → 재현 문단이다. 첫 문단 약 100단어, design_notes 합계 약 60단어(최대 85단어), 재현 문단 약 45단어로 배정한다. 절 제목에 결론이라는 기능이 드러나게 한다. 첫 문장은 이번 분석이 연구 질문에 주는 답으로 시작한다. 첫 문단은 최대 다섯 문장으로 종합 판단, 두 출처 제거의 의미, 일반화 한계를 결합한다. 문단 마지막에 첫 결론을 다시 쓰지 않는다. 아래 항목은 필요한 의미이며 완성된 문장이 아니다.

1. 종합 결론과 한계: 약 110단어에 세 기능을 결합한다. (a) ID 연결·assay 비교 가능성·출처 의존성 분석이 어떤 후속 질문을 좁혔는지 답한다 [17,1,15]. 대사 경로는 한 문장에서 구체적으로 비교한다. Diazepam의 CYP2C19/CYP3A4 관련 **oxidative metabolism**과 lorazepam의 UGT2B15 관련 **glucuronidation**을 이름으로 밝히고, 이 경로 차이가 fluvoxamine의 산화효소 억제 근거 및 별도 사람 PK 관찰과 함께 후속 검증 가설을 뒷받침하는 이유를 설명한다 [4,6,11,15]. 이는 기전 가설이며 비교 임상 위해·상승독성 입증이나 약물 대체 조언이 아니다. (b) 출처 지지의 민감도: E01과 재인용 E02를 제외하면 diazepam PK 추정의 포함 근거가 사라지고, 라벨을 제외하면 lorazepam PK·인지 관찰의 포함 근거가 사라진다. 효과를 다시 추정하지 않았다. (c) 후보 중심의 비체계적 검색, 초록·라벨과 별도 연구의 작은 표본이 일반화를 제한한다. 그림 3의 정량 비율은 E01에서만 계산했고 E03은 정성적으로 보여준다. 상세 수치나 연구 소개를 반복하지 않는다.
2. 미검증 관찰 가설: 아래 design 객체의 짧은 사실 필드를 채운다. status="untested observational design", population="psychiatric outpatients", index_event="new clinically recorded fluvoxamine prescription", group_a="existing diazepam users", group_b="existing lorazepam users", outcome="standardized psychomotor performance", window_days=14, greater_deterioration_in="group_a". index_event는 두 군 모두에 적용되는 공통 시작 시점이다. 예측은 A군의 악화가 B군보다 크다는 방향이며 아직 검증하지 않았다.
   design_notes는 각 키마다 정확히 한 문장을 새로 작성한다: data_status는 기존 진료 기록을 사용할 계획이나 이 프로젝트에서 아직 수집하지 않았음을, adjustment는 baseline performance, age, indication, other sedatives, exposure duration 및 가능하면 PK/genotype을, interpretation은 정밀한 near-null 또는 반대 방향 추정이 가설을 약화하고 넓은 구간은 불확실한 결과임을 설명한다. 이 세 문장에 모집단·두 비교군·새 처방·결과 지표·14일·방향을 다시 나열하지 않는다. design에 이미 표시된 정보는 그대로 두고 새로운 해석에만 분량을 사용한다. 설계가 지시문이나 과제 안내에서 비롯되었다는 설명은 출판할 문장이 아니다.
3. 마지막 서술 문단은 재현 설명이다 (citation_ids=[]). 영문 원고를 작성한 모델이 Solar Pro4라고 명시하고, 오프라인 실행 명령 `python experiment/run.py`와 `python experiment/visualization_v2/run.py`를 둘 다 이 문단에 그대로 적는다. 고정 데이터와 제공 skill로 원고를 작성했고 수치·그림은 Python으로 계산했음을 설명한다. 새 Solar 원고 작성은 계산 재현과 별도 단계다. 앞에 표시된 두 군, 시작 시점, 14일 가설을 마지막 문단에서 다시 서술하지 않는다.

## NEW CONTENT JSON: fill every field, do not change the layout

All strings are plain English. No embedded newlines, Markdown, HTML, surrogate citations or commentary. Supply headings and captions without numbering. Tables 1 and 3 have string-array rows with equal row lengths; Table 2 has the structured object rows below, rendered as three columns. `table` is null in sections 3,5,6. Figure-caption counts are exactly [0,1,1,1,2,0]. Paragraph counts are [2,1,1,1,2,2], matching the section instructions; section 6 additionally requires `design` and `design_notes`. Use one compact abstract around 150-180 words covering the question, cross-source analysis, key comparability/source-dependence finding and bounded conclusion. Write each prose field anew; the scaffold supplies citations, frozen factual categories and layout, not report prose.

{
 "schema_version":3, "title":"", "abstract_heading":"Abstract", "abstract":"",
 "sections":[
  {"heading":"", "paragraphs":[{"text":"", "citation_ids":["1","15","2","5"]},{"text":"", "citation_ids":["3","12","14","13","7"]}], "table":{"caption":"", "columns":[], "rows":[], "note":"", "citation_ids":["16","23","24"]}, "figures":[]},
  {"heading":"", "paragraphs":[{"text":"", "citation_ids":["4","16","17","18","19","20","23","1"]}], "table":{"caption":"", "columns":["Source","Extracted information","Connection/use"], "rows":[
   {"source":"Classroom crosswalk","measures":[{"count":373,"unit":"list rows"}],"connection":"","citation_ids":["23","24"]},
   {"source":"PubChem","measures":[{"count":8,"unit":"chemical forms"}],"connection":"","citation_ids":["16"]},
   {"source":"ChEMBL","measures":[{"count":820,"unit":"human-target binding and functional records"}],"connection":"","citation_ids":["17"]},
   {"source":"UniProt","measures":[{"count":11,"unit":"reviewed human proteins"}],"connection":"","citation_ids":["18"]},
   {"source":"Reactome","measures":[{"count":19,"unit":"membership rows"},{"count":16,"unit":"distinct pathways"}],"connection":"","citation_ids":["19"]},
   {"source":"Open Targets","measures":[{"count":302,"unit":"OCD evidence records"}],"connection":"","citation_ids":["20"]},
   {"source":"ClinPGx","measures":[{"count":3,"unit":"drug-gene annotations"}],"connection":"","citation_ids":["21"]},
   {"source":"CPIC","measures":[{"count":12,"unit":"drug-gene pair records"}],"connection":"","citation_ids":["22"]},
   {"source":"PubMed","measures":[{"count":14,"unit":"publication metadata records"},{"count":3,"unit":"guidelines"}],"connection":"","citation_ids":["25"]},
   {"source":"DailyMed","measures":[{"count":4,"unit":"curated evidence records"},{"count":1,"unit":"product label"}],"connection":"","citation_ids":["15"]}
  ], "note":"", "citation_ids":["23","24","16","17","18","19","20","21","22","25","15"]}, "figures":[{"caption":"", "citation_ids":["4","11","6","1","15","16","17","18","19","23"]}]},
  {"heading":"", "paragraphs":[{"text":"", "citation_ids":["17"]}], "table":null, "figures":[{"caption":"", "citation_ids":["17"]}]},
  {"heading":"", "paragraphs":[{"text":"", "citation_ids":["1","15","2","5"]}], "table":{"caption":"", "columns":[], "rows":[], "note":"", "citation_ids":["1","15","2","5"]}, "figures":[{"caption":"", "citation_ids":["1","15"]}]},
  {"heading":"", "paragraphs":[{"text":"", "citation_ids":["15","20"]},{"text":"", "citation_ids":["4","6","10","5","2"]}], "table":null, "figures":[{"caption":"", "citation_ids":["20"]},{"caption":"", "citation_ids":["1","15","4","6","10","5","2"]}]},
  {"heading":"", "paragraphs":[{"text":"", "citation_ids":["17","1","15","4","6","11"]},{"text":"", "citation_ids":[]}], "design":{"status":"untested observational design","population":"psychiatric outpatients","index_event":"new clinically recorded fluvoxamine prescription","group_a":"existing diazepam users","group_b":"existing lorazepam users","outcome":"standardized psychomotor performance","window_days":14,"greater_deterioration_in":"group_a"}, "design_notes":{"data_status":"","adjustment":"","interpretation":""}, "table":null, "figures":[]}
 ],
 "references_heading":"References"
}

반환 전 내부 점검: schema_version=3, 여섯 절·표 세 개·그림 캡션 다섯 개, 원출처 신원·단위·맥락 구성원·모집단, 각 본문 문단의 주장과 인용 대응, 관찰 PK와 미검증 임상 가설의 구별을 확인한다. 표 2는 객체 행, 6절은 design과 design_notes 객체 및 두 서술 문단이다. 표 1 주석은 목록 행 수를 `Yellow List: 197 rows; Green List: 176 rows`처럼 이름과 직접 연결해서 표시한다. 두 수치를 다른 곳에 반복하지 않는다. 이 점검 문구를 보고서에 넣지 않는다. 이전 보고서 없이 새로 작성한 JSON만 반환한다.
