# 데이터 선정 범위와 검증 가능한 질문

이번 분석은 INCB 목록 전체에서 위험도가 가장 높은 조합을 찾아낸 전수 비교가 아니다. 출발 자료는 Yellow 197행, Green 176행, 총 373개 **목록 행**이다. 중복 등재, 혼합물과 통계 행이 포함되므로 373개 고유 화합물로 세지 않는다.

문헌·공개 자료로 이상반응 예방 가설을 설명할 수 있는지를 기준으로 여섯 INCB 물질을 의도적으로 좁혔다. 목록·구조 식별의 명확성, 사람에서 측정한 병용 결과, 비교 사례와 반대 근거, 정신질환 및 개인차 자료, 출처 간 연결 가능성, 작은 추출본으로 재현 가능한지가 선정 기준이다. 이 기준에 임의 점수를 붙여 전체 목록을 순위화하지 않았다. 후보별 판단은 [candidate_screen.csv](curated/candidate_screen.csv)에 있다.

| 선택 | 질문에 기여하는 정보 | 비교 범위의 제한 |
|---|---|---|
| Diazepam–fluvoxamine | 직접 사람 PK 관찰과 산화 대사 근거 | 작은 건강인 연구이며 초록에 임상 위해 발생률이 보고되지 않음 |
| Lorazepam–fluvoxamine | 같은 병용 성분, 다른 대사 경로의 비교 사례 | 별도 연구의 라벨 기술; diazepam 병용군과 직접 비교하지 않음 |
| Alprazolam–fluvoxamine | 정신과 외래환자의 유전형·병용 PK 관찰 | 별도 건강인 정신운동 결과와 합쳐 유전형별 위해를 만들 수 없음 |
| Codeine 및 CYP2D6 억제 약물 | 대사 억제가 약효 저하 방향으로 이어질 수 있는 반례 | 네 opioid를 포함한 코호트이며 codeine 단독 CNS 결과가 아님 |
| Methadone–fluvoxamine | 실제 이상반응 사례를 검토한 보류 후보 | 동반 diazepam과 입원 후 치료 변경으로 두 약물 효과 분리 불가 |
| Methylphenidate–SSRI | 정신과 코호트의 유의한 위해 증가가 없었던 결과 | SSRI 계열 비교이며 CES1 연구는 다른 참여자 |

Fluvoxamine은 목록 밖에서 별도로 더한 공통 병용 성분이다. PubChem CID 5324346으로 확인하며, 수업 INCB 대조표와의 구조 키 비교는 **해당 없음**이다. 이는 구조 불일치나 검증 실패를 뜻하지 않는다. 염 형태는 별도 CID·ChEMBL ID를 유지한다.

## 수집 단위와 의도적으로 좁힌 범위

- **ChEMBL:** diazepam, lorazepam, fluvoxamine 원형·maleate의 네 분자 ID에서 사람 표적 B/F 기록을 조회했다. 반환 820행은 해당 조건의 페이지 수와 대조했다. 이 범위 안의 완전한 페이지 수집이 모든 약물·종·표적·독성 정보를 수집했다는 뜻은 아니다. Alprazolam은 문헌 확장이며 assay를 수집하지 않았다.
- **UniProt·Reactome·Open Targets:** 명시한 사람 유전자 11개, 그중 Reactome 조회 단백질 5개, OCD 질환 항목 하나의 직접 근거를 사용한다. 이 선택은 알려진 대사·수용체 맥락에 기반하며 전 유전체 검색이나 경로 활성 추정이 아니다. 대상 목록과 조회 조건은 [acquire_public.py](../experiment/acquire_public.py)에 있다.
- **PubMed·DailyMed·PGx:** PMID 14개(가이드라인 3개 포함)와 하나의 fluvoxamine 라벨, 선정한 약물–유전자 자료를 조회했다. 저장된 PMID 조회를 재실행할 수 있지만, 모든 문헌을 탐색·선별한 체계적 문헌고찰을 재현하는 코드는 아니다. 원저 전문을 모두 읽은 것도 아니다. [clinical_evidence.csv](curated/clinical_evidence.csv)의 `review_scope`와 `limitation`에 확인 수준을 기록했다.

주 사례를 지지하는 것은 역할이 다른 대사 연결과 직접 사람 PK 관찰의 조합이다. 공유 스크리닝 표적 수에는 비활성 기록도 포함되며, 그 숫자로 후보의 독성이나 시너지를 순위화하지 않는다. 엄격한 정량 조건에서 비교 가능한 개별 약물 assay 맥락이 없었던 결과도 보존하고, 조건 변경 및 출처 제외에 따른 변화를 분석했다. 자료 부족은 음성 결과나 안전성 증거로 바꾸지 않는다.

## 원자료에서 정규화 표까지의 재검사

```powershell
python experiment/verify_raw_normalization.py
```

저장된 공개 JSON 31개, 원자료 해시를 확인하는 요청 기록 `data/provenance/public_requests.jsonl`, 변환 코드만 빈 작업 폴더에 복사하고, Python 네트워크 연결을 차단한 뒤 공개 API 정규화 CSV 12개를 다시 만든다. 총 1,837행의 파일 해시를 제출 CSV와 비교한다. [검증 결과](../experiment/results/raw_normalization_validation.json)에 원자료·코드·재생성 표의 해시를 남긴다. 이 검사는 별도 정리한 문헌 근거표나 수업 원본의 추출을 자동 검증한 것은 아니다.
