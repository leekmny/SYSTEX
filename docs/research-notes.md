# 구현에 사용한 자료

2026-12-07 확인. 문서가 설명하는 기능, 이 프로젝트의 선택, 실제 기기에서 실행한 결과는 각각 해당 문서와 검증 기록에서 확인할 수 있습니다.

| 자료 | 적용한 범위와 한계 |
| --- | --- |
| [FastAPI 로컬 서버 실행](https://fastapi.tiangolo.com/deployment/manually/) | FastAPI와 Uvicorn을 연결하고 앱 서버 주소를 loopback으로 고정했습니다. 제품에 외부 문서 UI나 CDN을 넣지 않았습니다. |
| [Hypothesis 상태 시험](https://hypothesis.readthedocs.io/en/latest/stateful.html) | 동작열과 상태 불변식의 검사 방식을 검토했습니다. 제품의 번들 시험은 시드가 있는 자체 생성·변이기와 별도 판정기를 사용합니다. |
| [LLVM libFuzzer](https://llvm.org/docs/LibFuzzer.html) | 커버리지 피드백을 사용하는 방식과 구분했습니다. 여기서 실행한 입력 수와 독립 계약 결과를 측정하며 분기 커버리지는 미측정입니다. |
| [Linux 커널 시험](https://docs.kernel.org/dev-tools/testing-overview.html) | 커널 내부·외부 시험 범위를 확인했습니다. SYSTEX 대상은 앱에 포함된 순수 데이터 함수입니다. |
| [NIST SP 800-128](https://csrc.nist.gov/pubs/sp/800/128/upd1/final) · [Microsoft 보안 기준](https://learn.microsoft.com/en-us/windows/security/operating-system-security/device-management/windows-security-configuration-framework/windows-security-baselines) | 설정 기준을 기록하고 변경을 비교하는 배경 자료입니다. 프로젝트의 9개 교육용 규칙은 별도 정의하며 공식 기준 충족 인증에는 사용하지 않습니다. [규칙과 근거](snapshot.md) |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) 및 두 GGUF 원본 | 버전, 라이선스 표기, 파일 길이·해시, 로컬 HTTP 인터페이스를 기록했습니다. [모델 조사 기록](models.md) · [기계 판독 명세](../models/manifest.json) |

실행 웹 자산과 엔진은 패키지에 포함합니다. 모델 어댑터의 로컬 HTTP 통신만 제품 추론 경로에서 사용합니다. 네트워크 격리 여부는 플랫폼별 검증표를 따릅니다. 실행별 프로세스 메모리는 RSS 또는 운영체제가 보고한 작업 집합이며, 프로세스 간 공유 페이지를 단순 합산하면 중복될 수 있습니다. 전력은 측정하지 않았습니다.
