# 분석과 재현

과제의 연구 질문은 같은 정신과 약물인 fluvoxamine과 함께 연구된 INCB 등재 물질에서 관찰 근거가 어떻게 다른지, 그리고 그 차이를 설명할 기전과 개인차 자료가 어디까지 연결되는지다. 기존 병용 연구의 관찰과 반대 근거를 비교해 이상반응 예방을 위한 후속 연구 질문을 좁혔다. 분석은 후보 중심의 공개 자료 검토다. 문헌을 전수 검색하거나 환자별 위험을 추정하는 설계는 적용하지 않았다.

## 오프라인 실행

프로젝트 루트에서 저장된 발췌본으로 분석 표와 그림, 검증 결과, Solar 입력 번들을 생성한다.

```text
python experiment/run.py
python experiment/visualization_v2/run.py
```

검증 환경은 Windows와 Python 3.14.7이다. 직접·간접 의존성 23개의 버전을 [requirements.txt](../requirements.txt)에 고정했다. 시스템 패키지를 공유하지 않는 새 가상환경에서 PyPI 설치와 분석을 시험했다. 모델 반복 생성에는 그 설치가 검증된 가상환경을 명시적으로 재사용하며, 각 실행의 프로젝트와 OpenCode 설정·데이터·캐시·상태는 별도로 만든다. [환경 기록](environment.json), [처음부터 실행하는 방법](../REPRODUCING.md).

`python experiment/verify_raw_normalization.py`는 공개 API 응답 31개에서 정규화 CSV 12개(1,837행)를 빈 작업 폴더에 다시 만들고 제출 파일과 해시를 비교한다. 인터넷과 기존 CSV 복사를 사용하지 않는다. 원자료의 해시가 바뀌거나 정규화된 값이 변조되면 실패하는 검사도 포함했다. 이 범위는 문헌의 수동 근거 정리와 수업 원본 추출을 자동 검증한 것은 아니다. [검사 결과](results/raw_normalization_validation.json), [선정 범위](../data/SELECTION_METHOD.md).

로컬 Python 처리의 외부 연결을 차단한 재실행은 CSV 24개, 분석 요약 및 그림 8종의 PNG/PDF 16개를 SHA-256으로 비교한다. 실제 Solar 호출은 별도 네트워크 단계다. 저장된 보고서를 다시 조판하는 검사와 이전 보고서 없이 새 원고를 생성하는 검사는 [검토 기록](../report/fresh_generation_review.md)에 구분한다. 다른 운영체제나 별도 물리적 컴퓨터까지 검증한 것은 아니다.

[단백질–질환 식별자 감사표](results/tables/protein_disease_identifier_links.csv)는 원래 UniProt 교차참조와 정규화한 Ensembl ID, Open Targets 질환 ID, 원시 응답·조회 기록·CSV 행 번호를 함께 보존한다. 버전 접미사를 제거한 안정 ID로 연결하고 유전자명은 일치 여부 확인에만 쓴다. 11개 단백질의 12개 조회 ID 중 11개가 반환된 연관 자료와 일치했다. CYP2D6의 추가 ID는 미반환으로 남겼으며 0점이나 무위험으로 대체하지 않았다. 식별자 대응은 질환 인과관계의 증명이 아니다.

| 단계 | 코드·결과 |
| --- | --- |
| 원본 고정과 물질 선별 | [prepare_inputs.py](prepare_inputs.py)가 과제 배포본을 로컬에 복사하고 해시, 목록 행, 선별 물질을 기록한다. [후보 비교표](../data/curated/candidate_screen.csv)에는 채택·보류 사유를 남겼다. |
| 소규모 발췌와 근거 정리 | [acquire_public.py](acquire_public.py)는 공개 API 캐시에서 정규화 표를 만들고, [acquire_support.py](acquire_support.py)와 [curate_evidence.py](curate_evidence.py)는 보조 조회와 원문 점검에 기반한 표를 만든다. 보조 원시 응답과 배포본이 없는 환경에서는 저장된 CSV에서 재현을 시작한다. |
| 결합·시각화 | [analyze.py](analyze.py)가 식별자와 근거의 연결, 필터·제외 분석, 결과 CSV 및 matplotlib 그림 6종을 만든다. 원천 표와 그림별 한계는 [figure_manifest.json](results/figure_manifest.json)에 있다. |
| 검증·인계 | [verify.py](verify.py)는 입력 품질·참조 키와 격리 재실행을 검사한다. [verification.json](results/verification.json)에 결과를 남긴다. 번들은 선택한 결과 표와 그림의 원천 표를 고정해 [작성 지침](../skill/SKILL.md)에 전달한다. 모델 호출 단계는 [보고서 안내](../report/README.md)에 있다. |

## 분석 선택과 해석

- **후보 비교.** 목록 및 구조 일치, 사람에서 측정한 병용 평가변수, 비교 사례, 정신질환 맥락, 개인차, 자료 접근성을 확인했다. Diazepam–fluvoxamine의 주 근거는 8명 연구의 PK 변화다(E01). 라벨의 동일 결과(E02)는 해당 연구에 묶었다. Lorazepam–fluvoxamine은 별도의 12명 연구를 기술한 라벨(E03)에서 유의한 PK 상호작용이 보고되지 않았다. 인지 결과는 평균 저하가 더 크지 않았다는 서술이다. 두 연구의 직접 비교나 동등성 추정은 자료 범위를 벗어난다. [근거표](../data/curated/clinical_evidence.csv)
- **정량 비교의 범위.** ChEMBL에서 사람을 표적으로 한 결합·기능 기록 820행을 확보했다. 정확값(`=`), 양의 수치, nM, Ki·Kd·IC50·EC50, 허용된 품질 상태, 잠재 중복 제외 조건을 만족한 50행 중 두 약물이 assay·표적·지표·단위·출처가 모두 같은 맥락은 0개였다. AC50을 별도로 허용하면 64행과 해당 맥락 1개가 남는다. 품질 플래그를 허용한 진단 결과도 따로 저장했다. 두 물질이 같은 assay에 개별 기록된 결과는 병용 효과와 구분한다. [필터 비교표](results/tables/quantitative_filter_sensitivity.csv)
- **커버리지와 반대 근거.** 전체 기록 기준 공유 표적에는 비활성·스크리닝 음성도 포함된다. 표적 자료 자체가 없는 비교는 빈칸이다. 논문 또는 집계 데이터 묶음을 하나씩 빼서 표적 겹침의 변화를 확인했다. 주 PK 연구와 라벨의 재인용을 함께 제외하거나 라벨만 제외하여 각 임상 설명이 남는 출처에서 유지되는지도 검사했다. [출처 제외 결과](results/tables/leave_one_source_group_out.csv), [임상 근거 점검](results/tables/clinical_claim_sensitivity.csv)
- **정신질환과 개인차.** 강박장애 표적 근거는 적응증 맥락을 살피는 데 사용했다. 임상 선례, 문헌 및 유전 자료의 기록 수는 연구 수나 환자 수로 합산할 수 없다. Alprazolam–fluvoxamine 보조 사례에서는 정신과 외래 환자 23명의 유전형과 PK를 함께 관찰한 연구(E16)와 별도의 건강 지원자 PK·정신운동 수행 결과 연구(E17)를 분리했다. E16의 유전형군별 변동성은 평균 상호작용이나 유전형에 따른 임상 위해 발생률을 추정하는 데 사용할 수 없다. [정신질환 근거](results/tables/psychiatric_evidence_sources.csv), [PGx 자료 범위](results/tables/clinical_evidence_matrix.csv)

근거를 확인하는 데 사용한 수업 요건과 선택 방법의 적용 범위는 [수업자료 점검표](course_material_audit.md)에 정리했다.

## 추가 시각화와 작성 보조 도구

`visualization_v2/run.py`는 저장된 분석 표에서 출처 추적과 필터·출처 민감도 그림을 재생성한다. 모든 점과 연결의 출처 CSV, 입력·출력 해시, 물리적 그림 크기를 함께 남긴다. 선정 이유와 보류한 그림은 [시각화 검토](visualization_review.md)에 기록했다.

시각화 설계·검수에 Scientific Agent Skills의 `scientific-visualization`과 `matplotlib`, 주장과 근거 범위의 검토에 `scientific-critical-thinking` 절차를 참고했다. 사용한 문헌은 Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026), *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*, [arXiv:2609.00065](https://doi.org/10.48550/arXiv.2609.00065)이다. 2026-12-02에 arXiv의 2026-09-02 개정 기록을 확인했다. 이 출처는 작성 보조 절차의 출처이며 약물 효과의 과학적 근거가 아니다. 최종 보고서의 영문 서술은 실제 Solar Pro4가 작성한다.

## 로컬 Git 상태

저장소의 `main` 브랜치를 [비공개 GitHub 저장소](https://github.com/20251253-hub/data-mining-final-2026)에 업로드했다. 실제 GitHub 다운로드본으로 새 환경 설치와 Solar Pro4 원고 생성을 검증했으며, 실행 범위와 한계는 [전체 실행 기록](../report/github_full_generation_validation.json)에 남겼다. 교수님 열람 설정과 실제 과제 제출은 남아 있다. 외장 드라이브가 파일 소유권을 기록하지 않아 발생한 Git의 `dubious ownership` 오류는 이 저장소를 명시하는 명령별 설정으로 해결했다. 전역 Git 보안 설정은 변경하지 않았다.

```powershell
git -c safe.directory=D:/notebook/2-2_epdlxjakdlsld status
```

`.gitattributes`는 검증에 사용한 원시 응답·CSV·코드의 바이트를 보존한다. 출처별 재사용 범위는 [재사용 기록](../data/SOURCES_AND_REUSE.md)에 정리했다. 저장소의 공개 전환이나 교수님 접근 권한 설정은 실제 제출 전에 확정한다.
