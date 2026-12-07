# 이전 보고서 없이 처음부터 실행하기

이 경로는 `report/`의 기존 원고·수정 이력·대화 기록을 사용하지 않는다. 제출 파일 중 명시된 데이터와 코드, 작성 지침만 새 폴더에 복사하고, 빈 `report/`에서 분석·그림·실제 Solar Pro4 원고·DOCX·PDF를 차례로 만든다. GitHub ZIP을 풀어 실행해도 되며 `.git`은 필요 없다.

현재 제출 저장소는 비공개다. ZIP을 내려받으려면 접근 권한이 있는 계정으로 로그인한다. 교수님 열람 설정은 실제 제출 전에 완료한다. [제출 저장소](https://github.com/20251253-hub/data-mining-final-2026)

## 준비

실행 조건은 Windows, CPython 3.14.7, OpenCode CLI 2.1.0과 Chrome 또는 Edge다. 실제 시험은 Windows x64와 Chrome에서 수행했다. Edge 출력 경로는 코드에 포함되어 있지만 별도 실행 시험은 하지 않았다. Python은 [공식 배포본](https://www.python.org/downloads/release/python-3147/)을 사용할 수 있다. 다른 운영체제까지 검증했다고 주장하지 않는다.

Chrome 또는 Edge는 Windows의 표준 시스템 또는 사용자 설치 위치에서 찾는다. 실제 한 쪽짜리 PDF를 출력하고 텍스트를 읽는 사전 검사를 **Solar 호출 전에** 수행한다. PowerShell에서 이 저장소의 `.ps1`을 실행할 수 있어야 한다. 기관의 실행 정책이나 브라우저 설치 조건으로 검사가 실패하면 모델을 호출하지 않고 오류와 로그를 남긴다. 프로그램은 시스템·사용자 실행 정책을 변경하지 않는다. `Get-ExecutionPolicy -List`로 정책을 확인할 수 있다.

OpenCode가 없다면 Node/npm 환경에서 다음과 같이 설치한다. PowerShell 실행 정책에 영향을 덜 받도록 npm과 OpenCode의 `.cmd` 진입점을 명시했다. 설치 명령은 [공식 CLI 안내](https://opencode.ai/docs/#cli)에 근거하며, 실행 검증에 사용한 버전을 고정한다.

```powershell
npm.cmd install -g @opencode/cli@2.1.0
opencode.cmd --version
```

여러 OpenCode 버전이 설치된 경우 사전 검사에서 실제 선택된 버전을 확인한다. 2.1.0이 아닌 버전이 선택되면 공식 2.1.0 실행 파일의 폴더를 해당 PowerShell의 `PATH` 앞에 두거나 npm 전역 설치 위치를 확인한다. Windows 실행기는 `PATH`의 `opencode.exe`를 우선하고, 없으면 사용자 npm 설치 위치를 찾는다. 이번 모델 실행에는 공식 2.1.0 단독 실행 파일을 사용했다.

인증에는 실행자의 Upstage API 키와 사용 가능한 API 계정이 필요하다. [키 발급 안내](https://console.upstage.ai/docs/getting-started#get-an-api-key)를 따른다. 아래 실행은 키를 해당 PowerShell 프로세스의 `UPSTAGE_API_KEY` 환경변수로만 전달한다. 키를 명령문·로그·저장소 파일에 쓰지 않는다. 기존 OpenCode 로그인이나 대화 기록은 필요하지 않으며, 설치·분석·조판 하위 프로세스에는 키를 전달하지 않는다.

프로젝트 `opencode.json`은 공개 API 주소와 `aisdk:@ai-sdk/openai-compatible` 연결 방식을 명시한다. 연결 형식은 [공식 V1→V2 마이그레이션](https://opencode.ai/docs/migrate-v1/#providers)에 따른다. OpenCode 2.0.18은 이 형식을 지정해도 Upstage에 지원되지 않는 `store` 인자를 보내 새 환경에서 실패했다. 따라서 이 인자의 전송 범위를 수정한 2.1.0을 사용한다. [고정 버전의 수정 코드](https://github.com/anomalyco/opencode/blob/60c68d145a14127ce633e26aa5fdfb882a7baa6d/packages/ai/src/protocols/openai-chat.ts#L718-L731)

요청 모델은 실제 `upstage/solar-pro4`다. 이는 제공자의 별칭이며 고정 snapshot 또는 항상 같은 문장을 생성하는 설정이라고 주장하지 않는다. [Upstage 모델·요청 명세](https://console.upstage.ai/api/chat)

요청은 temperature 0, reasoning_effort high, max_tokens 40000이다. 추론과 최종 본문이 같은 출력 한도를 사용하므로, 24000 한도에서 본문이 잘린 실제 실패를 반영해 여유를 늘렸다. 이는 공식 128K 출력 한도 안에 있으며 응답 완료를 보장하는 설정은 아니다. 완전한 JSON과 `stop` 완료 상태가 모두 필요하다. [모델 한도](https://console.upstage.ai/docs/models/solar-pro-4), [추론 토큰 안내](https://console.upstage.ai/docs/capabilities/generate/reasoning).

## 한 번의 새 실행

압축을 푼 프로젝트의 루트에서 실행한다. 기본 작업 위치는 Windows의 임시 폴더다. 외장 드라이브를 사용하려면 `--work-root D:\report_checks`처럼 실제 존재하는 드라이브의 작업용 경로를 추가한다. 충분한 여유 공간과 쓰기 권한이 필요하다. 기존 저장소나 상위 `AGENTS.md`/OpenCode 프로젝트 설정이 있는 폴더는 격리를 위해 거부한다.

```powershell
$taskSolarSecret = Read-Host 'Upstage API key' -AsSecureString
$env:UPSTAGE_API_KEY = [System.Net.NetworkCredential]::new('', $taskSolarSecret).Password
try {
    python experiment/regenerate_report.py --generate
} finally {
    Remove-Item Env:UPSTAGE_API_KEY -ErrorAction SilentlyContinue
    $taskSolarSecret.Dispose()
}
```

이 명령은 다음을 수행한다.

1. 기존 보고서·분석 결과·그림·비공개 기록을 제외한 입력만 복사한다.
2. 시스템 패키지를 공유하지 않는 Python 가상환경을 만들고 `requirements.txt`의 직접·간접 의존 버전을 PyPI에서 설치한다.
3. Windows PDF 출력 사전 검사를 수행하고, 새 원고 생성 모드에서는 OpenCode가 정확히 2.1.0인지 확인한다. 이어서 Python의 외부 네트워크 연결을 차단한 상태로 고정 데이터에서 분석과 두 그림 폴더를 다시 생성·검사한다. 사전 검사 실패 시 모델을 호출하지 않는다.
4. 별도 OpenCode 설정·데이터·캐시·상태 폴더에서 새 Solar 작성 세션을 실행한다. 키만 환경변수로 전달하며 기존 인증 저장소나 세션 데이터베이스는 열지 않는다. 토큰 한도 등으로 OpenCode가 같은 새 세션에서 자동으로 이어 쓸 수 있으며, 실제 제공자 응답 단계와 완료 상태를 기록한다.
5. 새 원응답의 서술을 보존하고 항목별 값과 출처를 검증한 뒤 DOCX/PDF에 배치한다. 입력 해시, 모델 기록, 문장 보존, 출처 ID와 분량도 확인한다. [응답 형식과 저자성](report/README.md#입력과-저자성)

새 작업 폴더 경로가 화면에 출력된다. 결과는 그 아래 `project/report/final_report.pdf`, `project/report/final_report.docx`, `fresh_generation_validation.json`, `logs/`에 남는다. 원래 제출 보고서는 덮어쓰지 않는다. 필수 지침·표·그림·인용·저자성 검사에 실패한 실행은 오류로 종료하며 원응답과 로그를 보존한다. 다른 모델로 바꾸거나 이전 원고를 가져오는 대체 경로는 없다.

`--generate`를 생략하면 설치·Windows PDF 출력·분석·그림·입력까지 시험하며 모델 사용량은 발생하지 않는다. 기본 명령은 새 환경을 설치한다. 여러 번 모델의 독립 생성을 시험할 때만 `--venv-from <앞선 실행 폴더>`로 이미 설치 검사를 통과한 Python 환경을 재사용할 수 있다. 이 경우에도 보고서 입력 폴더와 모델 세션은 매번 새로 만들며, 환경 재사용 사실을 결과에 기록한다.

최신 독립 실행 Q·R은 비공개 GitHub의 `980bb84` ZIP에서 각각 파일 585개를 내려받아 검증했다. 실행마다 허용된 입력 80개를 새 프로젝트에 복사하고, 빈 보고서 폴더와 새 Solar Pro4 세션에서 원고를 한 번씩 생성했다. 검증된 I의 Python 환경과 OpenCode 2.1.0 실행 파일만 재사용했다. GitHub 파일에서 독립 실행 Q·R을 수행했고, 1개 원고가 과학·편집·전 페이지 검수를 통과했다. 사전에 정한 기준으로 Q를 채택했다. 제출본은 PDF 11쪽, 참고문헌 포함 약 3,214단어이며 그림 5개와 표 3개를 담았다. 채택 원고는 회귀 테스트 151개도 통과했다. [검증 소스](https://github.com/20251253-hub/data-mining-final-2026/tree/980bb84aea3a2ec678cd9a856807cec15a02b95e) · [두 실행의 전체 판정](report/metadata_checks/summary.json)

별도 I 실행에서는 npm으로 OpenCode 2.1.0을 새 경로에 설치하고, 고정 Python 패키지 23개를 새 가상환경에 설치해 전체 실행을 완료했다. 설치·실행 성공과 원고 내용의 채택 여부는 별개다. I/J, K/L, M/N, O/P는 내용 또는 출력 계약 문제로 채택하지 않았으며, 실패 기록도 보존한다. [I 설치 증거](report/quality_checks/trial_I/) · [I/J 판정](report/quality_checks/closed_results.json) · [K/L 판정](report/structure_checks/closed_results.json) · [M/N 판정](report/followon_checks/closed_results.json) · [O/P 판정](report/predicate_checks/closed_results.json)

검증은 같은 Windows x64 컴퓨터와 Chrome에서 수행했다. 교수님이 실행할 때는 비공개 저장소 접근 권한과 본인의 Upstage API 키가 필요하다. 재현은 제출한 데이터 추출본에서 시작한다. 강의 원본 파일이나 데이터베이스 전체를 다시 받아 추출하는 과정은 범위 밖이다. [데이터 범위](data/README.md) · [이전 검증 이력](report/fresh_generation_review.md)

## 무엇이 같아야 하는가

과제 안내에 따라 문장이나 페이지 배치까지 완전히 같을 필요는 없다. 고정 입력의 분석 결과, 단위·출처·집단의 해석, 핵심 결론과 자료 공백이 유지되는지가 기준이다. [원천 기반 심사 기준](skill/fresh_review_contract.json)은 이 기준을 구체화한다. 자동 검사 통과는 과학적 정확성 전체의 보증이 아니며, `generated_pending_scientific_review`는 별도 내용 검토 전이라는 뜻이다. 실제 독립 생성본에 대한 판정은 [새 생성 검토 기록](report/fresh_generation_review.md)에서 확인한다.

첫 채점 모의 실행에서 분석 CSV 24개와 그림 PNG 8개의 바이트가 일치했다. 바이트가 달랐던 그림 PDF는 압축을 풀어 페이지 내용과 리소스를 대조했으며, 비교한 내용은 일치했다. PDF 바이트는 압축 환경에 따라 달라질 수 있다. [산출물 비교 기록](report/grader_checks/summary.json)

저장된 원고를 다시 조판하는 `python experiment/reproduce_report.py`는 Git checkout에서 실행하는 별도 검사다. 그 성공을 새로운 Solar 원고 생성의 성공으로 해석하지 않는다. API 접근, 패키지 설치, 모델 응답 또는 검토에 실패하면 실패 원인을 그대로 보고하며, 제출 당시 문서를 대신 출력하고 새 생성 성공으로 표시하지 않는다.
