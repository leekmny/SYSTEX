# SYSTEX · 교육용 시험 보고서

- 실행 ID 60402fa86157452c8a402f8ce603a621
- 자료 출처 번들 교육용 모델
- 상태 completed
- 시작 2026-12-07T05:05:49.853+00:00
- 실행 환경 Linux / aarch64
- 출력 SHA-256 c07fd48fc5f11b0c53bd0be5fb3574d66cf76d665ba52c4969e78b9d5ea13999

설정 판정은 제공된 스냅샷 범위에 적용됩니다. 번들 시험은 프로젝트의 가상 데이터 모델을 측정합니다.

| 항목 | 판정 또는 값 | 근거 ID | 설명 |
| --- | --- | --- | --- |
| 정규화한 표시 이름 | fail | L001, L003 |  |
| 형식 오류 입력 거부 | pass | L002 |  |
| 실행 사례 | 96 |  |  |
| 유효 입력 | 85 |  |  |
| 예상한 거부 | 11 |  |  |
| 계약 위반 발생 | 73 |  |  |
| 중복 분류 후 그룹 | 1 |  |  |

## 근거와 실행 기록

```json
{
  "id": "60402fa86157452c8a402f8ce603a621",
  "kind": "lab",
  "label": "parser · v1",
  "status": "completed",
  "source_kind": "educational_model",
  "created_at": "2026-12-07T05:05:49.853+00:00",
  "finished_at": "2026-12-07T05:05:49.965+00:00",
  "app_version": "1.0.0",
  "architecture": "aarch64",
  "runtime_os": "Linux",
  "config": {
    "cases": 96,
    "seconds": 15.0,
    "seed": 42,
    "target": "parser",
    "version": "v1"
  },
  "config_sha256": "a97836211f001ab3223ea6e7a719600f23ff646e34ad530fea10baaaae8a52d7",
  "payload": {
    "app_rss_bytes_at_finish": 54362112,
    "architecture": "aarch64",
    "branch_coverage": null,
    "budget": {
      "cases": 96,
      "max_input_bytes": 512,
      "max_relation_pairs": 9,
      "max_state_steps": 12,
      "seconds": 15.0,
      "seed": 42
    },
    "config_sha256": "38218e11ff52860e5f2682bd76bae08eae50f86ed93bc118cb65ff4c38f37f12",
    "elapsed_seconds": 0.10274098900026729,
    "engine_version": "systex-lab/1",
    "evidence": {
      "L001": {
        "case": 1,
        "check_id": "label_set",
        "expected": [
          "audit",
          "log",
          "trace"
        ],
        "input_sha256": "dbe7c6dcad39dbd8ac24954ed7533e53cd474db8196392e2136f122da6e91c4e",
        "method": "generation",
        "observed": [
          "audit",
          "audit",
          "log",
          "trace",
          "trace"
        ],
        "original_input": {
          "labels": [
            "audit",
            "TRACE",
            "audit",
            " audit",
            " audit",
            " trace",
            " audit",
            "log",
            "audit",
            "audit"
          ]
        }
      },
      "L002": {
        "case": 3,
        "check_id": "input_rejection",
        "expected": "rejected",
        "input_sha256": "ca0ac56d6ae4097e20a3a533e5c158eef30448c1531a5018cd486f7a45b79b71",
        "method": "mutation",
        "observed": "rejected",
        "original_input": {
          "labels": [
            "trace",
            "trace",
            " trace",
            " trace",
            "log",
            "LOG",
            " log",
            "log",
            " audit",
            "unlisted"
          ]
        }
      },
      "L003": {
        "case": 19,
        "check_id": "label_set",
        "expected": [
          "trace"
        ],
        "input_sha256": "3375e5bd1aa40ac4dbd4f60107230b5fdb8eefca84e01ee63f668e82a10f12f9",
        "method": "generation",
        "observed": [
          "trace"
        ],
        "original_input": {
          "labels": [
            "TRACE"
          ]
        }
      }
    },
    "executed": 96,
    "expected_rejections": 11,
    "findings": [
      {
        "actual": [
          "audit",
          "audit",
          "log",
          "trace",
          "trace"
        ],
        "check_id": "label_set",
        "dedup_key": [
          "parser",
          "v1",
          "label_set",
          "result_mismatch"
        ],
        "error_type": "result_mismatch",
        "evidence_id": "L001",
        "expected": [
          "audit",
          "log",
          "trace"
        ],
        "first_case": 1,
        "input_sha256": "dbe7c6dcad39dbd8ac24954ed7533e53cd474db8196392e2136f122da6e91c4e",
        "minimization": {
          "attempts": 12,
          "input_sha256": "38d7aa2227e9094c83de72779610099962a5904c66b6b3c0507ad81711c39217",
          "minimal_input": {
            "labels": [
              " audit",
              "audit"
            ]
          },
          "status": "one_minimal_by_row_deletion"
        },
        "occurrences": 73,
        "original_input": {
          "labels": [
            "audit",
            "TRACE",
            "audit",
            " audit",
            " audit",
            " trace",
            " audit",
            "log",
            "audit",
            "audit"
          ]
        },
        "other_cases": [
          {
            "case": 2,
            "input_sha256": "5599897f0c5d79a50307716b88e70e55d1f9cf078b0b2b8ea05cd8795e1bb7ab",
            "original_input": {
              "labels": [
                "trace",
                "trace",
                " trace",
                " trace",
                "log",
                " log",
                "log",
                " audit"
              ]
            }
          },
          {
            "case": 4,
            "input_sha256": "5a9263b237218f27db2806bf5b7163e44f671de1b5f1f724520e198bf724d7c3",
            "original_input": {
              "labels": [
                "audit",
                "log",
                "AUDIT",
                "AUDIT"
              ]
            }
          },
          {
            "case": 5,
            "input_sha256": "27d032f5dd053502e69e8841e6ca2bf8b5741e75998a42161bcc660f4685a2e5",
            "original_input": {
              "labels": [
                "TRACE",
                " audit",
                " log",
                "AUDIT",
                " audit"
              ]
            }
          },
          {
            "case": 6,
            "input_sha256": "d2bbb9e56d2ae173f3ab48e029e97b3425cbbe7df81314525bba618e2ccecc97",
            "original_input": {
              "labels": [
                "TRACE",
                " audit",
                " log",
                "AUDIT",
                " audit",
                " LOG"
              ]
            }
          },
          {
            "case": 7,
            "input_sha256": "d3f8660d571b51facb35a6b449c82764cd8ddbd58c89ab5cf4189bf2cb76e5bd",
            "original_input": {
              "labels": [
                " log",
                " audit",
                "audit",
                "trace",
                "log",
                "audit",
                "LOG",
                " log",
                "log"
              ]
            }
          },
          {
            "case": 8,
            "input_sha256": "b2eaa08465a6179c7f692115bb08f1caed865460c143fa8fca6844b6b9a89a6b",
            "original_input": {
              "labels": [
                "log",
                "TRACE",
                " trace",
                "trace",
                " trace"
              ]
            }
          },
          {
            "case": 9,
            "input_sha256": "2b7e5df2b6d6a47bfed9c8ca6a2c2cce72982dcdb21cb47c7e56f17e3763d7a9",
            "original_input": {
              "labels": [
                "log",
                "TRACE",
                " trace",
                "trace",
                "trace",
                " trace"
              ]
            }
          },
          {
            "case": 10,
            "input_sha256": "ed7fa50b8307bc4efdd18845332b473f699189b864a15e02afc1d96a857e41bb",
            "original_input": {
              "labels": [
                "audit",
                "LOG",
                " log",
                " trace",
                " audit",
                "log",
                "audit",
                "LOG",
                "log",
                " audit",
                "TRACE"
              ]
            }
          },
          {
            "case": 11,
            "input_sha256": "00857865af8a914f37767161c8ccb6bdb373537b4916b456f352a9c6422afde6",
            "original_input": {
              "labels": [
                "TRACE",
                " log",
                "log"
              ]
            }
          },
          {
            "case": 13,
            "input_sha256": "e939d1100ee90ed196d3fe39eee12f915cfa660568a53da4a2dc18cc521d1600",
            "original_input": {
              "labels": [
                " trace",
                "TRACE",
                " trace"
              ]
            }
          },
          {
            "case": 14,
            "input_sha256": "d4ba9de490e913c8c357a008b6ed9a2cb67c93226807a5e538448d9b2f674197",
            "original_input": {
              "labels": [
                "TRACE",
                "log",
                " audit",
                "log",
                "audit",
                " audit"
              ]
            }
          },
          {
            "case": 15,
            "input_sha256": "a0bc205d290a0448f6b78bf39d16653aa18aa8b91ce983f45351eb57b33b288c",
            "original_input": {
              "labels": [
                "TRACE",
                "log",
                " audit",
                "log",
                "audit",
                " audit",
                "LOG"
              ]
            }
          },
          {
            "case": 16,
            "input_sha256": "f4fc540e04f6e85efbd7dc3dc4dbaa046948074eb94c69da17f61be8d2a32e8c",
            "original_input": {
              "labels": [
                " log",
                "AUDIT",
                " log",
                " log",
                " log",
                " audit",
                "trace",
                " trace",
                " log",
                "log"
              ]
            }
          },
          {
            "case": 17,
            "input_sha256": "0a0652ce2837c24e9e91cd39326fefd5fc055d286410f939958cedd51b4f7ad3",
            "original_input": {
              "labels": [
                "log",
                "log",
                " trace",
                " log"
              ]
            }
          },
          {
            "case": 18,
            "input_sha256": "b37b7e2b55b39e14df9e3afe30d5dd0d37d8c73a6fed0fcfd947b6221539bb57",
            "original_input": {
              "labels": [
                "log",
                "log",
                " trace",
                " log",
                "LOG"
              ]
            }
          },
          {
            "case": 20,
            "input_sha256": "bb9a38c256c9c284f6f796d810e3810f0880d3d112264e70c821cd695ed53645",
            "original_input": {
              "labels": [
                " trace",
                "audit",
                "log",
                " trace",
                " audit",
                "LOG",
                "audit",
                "LOG",
                "audit",
                " audit"
              ]
            }
          },
          {
            "case": 22,
            "input_sha256": "7b40153e3cba7de328c8129a7e82ae6d2f9bc29eb1889e9ee2457b66efa9eb8f",
            "original_input": {
              "labels": [
                "log",
                "trace",
                " audit",
                " log",
                "AUDIT",
                " trace",
                "log",
                " trace",
                "trace",
                "TRACE",
                " log"
              ]
            }
          },
          {
            "case": 23,
            "input_sha256": "3e068a72fd8ddbd84cda0e7acff23482ca732931039a318360c7e89d5996ad0c",
            "original_input": {
              "labels": [
                "LOG",
                "TRACE",
                "audit",
                "audit",
                "log",
                " trace",
                " audit",
                "audit",
                " audit",
                "trace"
              ]
            }
          },
          {
            "case": 24,
            "input_sha256": "02e16d2ced980ff89d799d2e7b92ad034ce521e7b6be6c3797638859d475053b",
            "original_input": {
              "labels": [
                "LOG",
                "AUDIT",
                "TRACE",
                "audit",
                "audit",
                "log",
                " trace",
                " audit",
                "audit",
                " audit",
                "trace"
              ]
            }
          },
          {
            "case": 26,
            "input_sha256": "34deee8e2ef345b032e67559b4ac04489fbecc1762bb13afe1b8baac1e5fb5cf",
            "original_input": {
              "labels": [
                " audit",
                "AUDIT",
                "TRACE",
                " audit",
                " audit"
              ]
            }
          },
          {
            "case": 27,
            "input_sha256": "f153f831b656b58ab13211a4fbf27c93f9f50fe7e0233cafac4130d865da666a",
            "original_input": {
              "labels": [
                " audit",
                "AUDIT",
                "TRACE",
                " audit",
                " AUDIT",
                " audit"
              ]
            }
          },
          {
            "case": 28,
            "input_sha256": "ac1ea8d16e8b5683bd62ae1e1ee8d645c9ae181d68cfe2ed0bf34777846f9e17",
            "original_input": {
              "labels": [
                "AUDIT",
                "log",
                "audit",
                "TRACE",
                "LOG",
                "LOG",
                "trace"
              ]
            }
          },
          {
            "case": 29,
            "input_sha256": "3a64a864009e74799c0c6bf38feb76e913e4116690c73e6397309d4c3e39ab2b",
            "original_input": {
              "labels": [
                " trace",
                "audit",
                " log",
                "log",
                "audit",
                " audit",
                "log",
                "log",
                "LOG",
                "audit"
              ]
            }
          },
          {
            "case": 32,
            "input_sha256": "c66d03d7b6755d3a46e22ccca02ba6beb991950046b68548380d7b4c1afb5898",
            "original_input": {
              "labels": [
                "audit",
                "audit",
                "LOG",
                "log",
                "log",
                "AUDIT",
                "AUDIT",
                "LOG"
              ]
            }
          },
          {
            "case": 33,
            "input_sha256": "65a8f2632de2405bfb35c690bba5c1280975d618c7dfc1a8b9f08550700dee32",
            "original_input": {
              "labels": [
                "audit",
                "audit",
                "LOG",
                "log",
                "log",
                "AUDIT",
                "LOG",
                "AUDIT",
                "LOG"
              ]
            }
          },
          {
            "case": 34,
            "input_sha256": "70a4757f6e376c72c2d60dc2f6e263a9f58964c27cabcbc877b03c6bfa300659",
            "original_input": {
              "labels": [
                " trace",
                " trace",
                "log",
                "AUDIT",
                "audit",
                " trace",
                "trace",
                "TRACE",
                "audit",
                "TRACE",
                " trace"
              ]
            }
          },
          {
            "case": 35,
            "input_sha256": "38d7aa2227e9094c83de72779610099962a5904c66b6b3c0507ad81711c39217",
            "original_input": {
              "labels": [
                " audit",
                "audit"
              ]
            }
          },
          {
            "case": 36,
            "input_sha256": "608f63944ad0b22a1e8cf88836e7e5c48034172a7ca4dc50a49d2fff8cc86568",
            "original_input": {
              "labels": [
                " audit",
                "audit",
                " AUDIT"
              ]
            }
          },
          {
            "case": 38,
            "input_sha256": "34207e7299d580abc51c9e4e462efb32d3883a9bff537c5f3b8def0d114c4abc",
            "original_input": {
              "labels": [
                " audit",
                " audit",
                "trace",
                "trace",
                " log",
                " trace"
              ]
            }
          },
          {
            "case": 40,
            "input_sha256": "91b72401138f57f4e51f0cce4b139477926ff8fb1e3345baf2d29124fe5c322a",
            "original_input": {
              "labels": [
                " audit",
                "TRACE",
                "AUDIT",
                "log"
              ]
            }
          },
          {
            "case": 41,
            "input_sha256": "b75e11a1cc021e79c90142a8f19cd4550c50b955f128be6971180ae5da652573",
            "original_input": {
              "labels": [
                "TRACE",
                "LOG",
                "audit",
                " log",
                "trace",
                " audit",
                " audit",
                "log",
                "log",
                "AUDIT"
              ]
            }
          },
          {
            "case": 42,
            "input_sha256": "ff207903b1e2e8fdc06df79642d97c4d8a2b14f3e158fc75930a6082351347ca",
            "original_input": {
              "labels": [
                "TRACE",
                "LOG",
                "TRACE",
                "audit",
                " log",
                "trace",
                " audit",
                " audit",
                "log",
                "log",
                "AUDIT"
              ]
            }
          },
          {
            "case": 43,
            "input_sha256": "236d59eb3dd747506c80932c0c28ff50b55166066b2828839c4459b25360c895",
            "original_input": {
              "labels": [
                " trace",
                " log",
                " trace",
                " audit",
                "TRACE",
                "trace",
                "AUDIT"
              ]
            }
          },
          {
            "case": 45,
            "input_sha256": "c151911463ebc98d2bd595c7fa7fbebbc730685367075cd5c807ceb2c9fd45a9",
            "original_input": {
              "labels": [
                " audit",
                " AUDIT"
              ]
            }
          },
          {
            "case": 46,
            "input_sha256": "6aa4686a95846c8c2071c6b5557c9a1fe254a3a5395762cb158d510793272dc5",
            "original_input": {
              "labels": [
                "trace",
                "TRACE",
                " audit",
                "TRACE"
              ]
            }
          },
          {
            "case": 47,
            "input_sha256": "b3953d4074399fb10a0fb412b9f08577c6e23a90cc0ea22653e81560d1610125",
            "original_input": {
              "labels": [
                "LOG",
                "audit",
                "TRACE",
                "log",
                "AUDIT",
                " audit",
                "log",
                "TRACE"
              ]
            }
          },
          {
            "case": 51,
            "input_sha256": "2a3ed38c74e5ff592654c023528f9946da51713673f7dbb49f097f226a8c0bd8",
            "original_input": {
              "labels": [
                " AUDIT",
                " audit"
              ]
            }
          },
          {
            "case": 52,
            "input_sha256": "bb3a9979f8eaa97142b14c9540e1654dab1658342d711dfa4bdaaf9c7faa18a8",
            "original_input": {
              "labels": [
                " trace",
                "AUDIT",
                "audit",
                "LOG",
                "AUDIT"
              ]
            }
          },
          {
            "case": 54,
            "input_sha256": "30197baf951ff348c7cf83fa9b94f0547dddf86f685e06d106c05666ca55da33",
            "original_input": {
              "labels": [
                "trace",
                "TRACE",
                "trace",
                " log"
              ]
            }
          },
          {
            "case": 55,
            "input_sha256": "f21d2a8e66b305f8def808c68f35bf8bbba9b4080c20561f954785107462237a",
            "original_input": {
              "labels": [
                "audit",
                "log",
                " audit"
              ]
            }
          },
          {
            "case": 56,
            "input_sha256": "43c6458095f926288ec4b47abd3b3125d90b5cba9336980d4f686f0f7b70cf46",
            "original_input": {
              "labels": [
                " log",
                "trace",
                "log",
                "trace",
                "log"
              ]
            }
          },
          {
            "case": 58,
            "input_sha256": "f47c994f7811f0444112fa683333ee4a30717becb389595705cfe3ff1e8bffc8",
            "original_input": {
              "labels": [
                "LOG",
                "log",
                "audit"
              ]
            }
          },
          {
            "case": 59,
            "input_sha256": "d7b15de4df9ee08fdd33846cb998c073c10fabb56419efa94929c85586d9ec3e",
            "original_input": {
              "labels": [
                "AUDIT",
                "LOG",
                "AUDIT",
                " log",
                "TRACE",
                " trace",
                "log",
                "AUDIT",
                " audit",
                "log"
              ]
            }
          },
          {
            "case": 60,
            "input_sha256": "26234f32e6546817b1c186b770e41313969fc1dfe9a24bb7efd520f40e30bf22",
            "original_input": {
              "labels": [
                "AUDIT",
                "LOG",
                "AUDIT",
                " log",
                "TRACE",
                " trace",
                "log",
                "AUDIT",
                " audit",
                "log",
                "log"
              ]
            }
          },
          {
            "case": 61,
            "input_sha256": "0ddf2b723ba8770d442e3011a10e08540602fe3d419fe6a897d4c1a72015fb50",
            "original_input": {
              "labels": [
                " log",
                "LOG",
                " trace",
                "AUDIT",
                "trace",
                "log"
              ]
            }
          },
          {
            "case": 62,
            "input_sha256": "e97a1cc1202a77ecea67e5909b65529270e535169e9389fd19238a87ed0d07cf",
            "original_input": {
              "labels": [
                "log",
                " trace",
                " trace",
                " trace",
                "trace",
                "LOG",
                " audit",
                " log",
                " log",
                " audit",
                " log"
              ]
            }
          },
          {
            "case": 63,
            "input_sha256": "57b6c351feec36a436bdecf8cc7df4d96d12ca3ebcf62c6016bfea6d2942cfdb",
            "original_input": {
              "labels": [
                "log",
                " trace",
                " trace",
                " trace",
                "trace",
                "LOG",
                " audit",
                " log",
                " log",
                " audit",
                "TRACE",
                " log"
              ]
            }
          },
          {
            "case": 64,
            "input_sha256": "56eb4c9b974088de2b14b5fc9c03737ec7fd1ab070e55b6c90c0366d27712d7b",
            "original_input": {
              "labels": [
                "LOG",
                "TRACE",
                "trace",
                "AUDIT",
                "TRACE",
                " trace"
              ]
            }
          },
          {
            "case": 67,
            "input_sha256": "7b991954f179177ddf0e94bcaa1956bfc5550c95960c4eb62cac8e2f0a5fbb82",
            "original_input": {
              "labels": [
                "AUDIT",
                " trace",
                "TRACE",
                "LOG"
              ]
            }
          },
          {
            "case": 68,
            "input_sha256": "c728e32488c5ad9a2793fe0a00e0c459096295559ee1d9c9a0e5a779caaf3b4e",
            "original_input": {
              "labels": [
                "trace",
                "TRACE",
                "trace",
                "trace",
                " log",
                " trace",
                "TRACE"
              ]
            }
          },
          {
            "case": 69,
            "input_sha256": "28d26c00cdfc2d36dd4e99bc586840cc90b999f48978ba537e091371807fd2fc",
            "original_input": {
              "labels": [
                "trace",
                "TRACE",
                "trace",
                "TRACE",
                "trace",
                " log",
                " trace",
                "TRACE"
              ]
            }
          },
          {
            "case": 70,
            "input_sha256": "ea90349f75de05730f8fed82c68bc6e2e4433eeac3cf6ef6d249a6989ff105c2",
            "original_input": {
              "labels": [
                "log",
                "audit",
                "audit",
                "AUDIT",
                "trace",
                "LOG",
                " trace",
                " audit",
                "TRACE",
                "LOG"
              ]
            }
          },
          {
            "case": 71,
            "input_sha256": "eaaf350fad22c4e1098e5c0c66e7024d7df3068c287338548425930f8d952f55",
            "original_input": {
              "labels": [
                " audit",
                "trace",
                "AUDIT"
              ]
            }
          },
          {
            "case": 72,
            "input_sha256": "de83f3687714a3f62d126bab9131e03347b58a3064636ca99c567162a7b9888c",
            "original_input": {
              "labels": [
                " audit",
                " AUDIT",
                "trace",
                "AUDIT"
              ]
            }
          },
          {
            "case": 73,
            "input_sha256": "8c2e2cb1fb4c8b239b24e862f20f56a47faa3854652814263bf79c9d1f38cceb",
            "original_input": {
              "labels": [
                " trace",
                "log",
                "trace",
                "AUDIT",
                "AUDIT",
                " trace",
                " trace",
                "LOG",
                " trace",
                "TRACE",
                "TRACE",
                " audit"
              ]
            }
          },
          {
            "case": 74,
            "input_sha256": "22d753c894c7d4b28a0b05516f45b3bbcbcc2607030d9627479aba7226a9989d",
            "original_input": {
              "labels": [
                "LOG",
                " audit",
                " log",
                " log",
                "AUDIT",
                "log",
                "TRACE"
              ]
            }
          },
          {
            "case": 76,
            "input_sha256": "e4d05437b7d7d50d5390110da9e288de33713f7716b269841c4047b94c4fb017",
            "original_input": {
              "labels": [
                " log",
                "audit",
                "audit",
                " log",
                " audit"
              ]
            }
          },
          {
            "case": 78,
            "input_sha256": "b106b5a29f36c856afc50f3c2857aeaf2d04bcfb2b069b6e31127cf9dd7a8e67",
            "original_input": {
              "labels": [
                "log",
                "AUDIT",
                "LOG",
                "TRACE"
              ]
            }
          },
          {
            "case": 80,
            "input_sha256": "bc7849953d841e70ddcf56baf7d6684f1c8bd097b57dd800ad819c785527cac7",
            "original_input": {
              "labels": [
                "log",
                "LOG",
                "LOG",
                " trace",
                " trace",
                "trace"
              ]
            }
          },
          {
            "case": 81,
            "input_sha256": "eb965a7d4c32afd955b567a60124f2336c6dc7948d8cdaa67dd63c1f5eb9a0b5",
            "original_input": {
              "labels": [
                "log",
                " TRACE",
                "LOG",
                "LOG",
                " trace",
                " trace",
                "trace"
              ]
            }
          },
          {
            "case": 82,
            "input_sha256": "656c021d8059a9057d980469208139a1e117debf278350006c50502ec9a3eb45",
            "original_input": {
              "labels": [
                "LOG",
                "AUDIT",
                " log",
                "TRACE"
              ]
            }
          },
          {
            "case": 83,
            "input_sha256": "2f7b907ea18c90d1a42a532391c2e98501aee28b96b0a727df7f2422d8416b63",
            "original_input": {
              "labels": [
                "AUDIT",
                " audit",
                "trace",
                " log",
                " trace",
                "audit",
                "TRACE",
                "AUDIT",
                "audit",
                "LOG",
                "log"
              ]
            }
          },
          {
            "case": 85,
            "input_sha256": "c7dbbab6bd96e54701134c4d5cd95ce8675df39ad7652e99bc208fb526cb21b3",
            "original_input": {
              "labels": [
                "LOG",
                "LOG",
                "AUDIT",
                " audit",
                "trace"
              ]
            }
          },
          {
            "case": 86,
            "input_sha256": "907c38cd00b42cf9c7989d01b507889f67bfe069b396f8a9b8af553b96060782",
            "original_input": {
              "labels": [
                " audit",
                " audit",
                "audit",
                "audit",
                " audit"
              ]
            }
          },
          {
            "case": 87,
            "input_sha256": "10fd9c7a85d0328a08639e3191f135ffe0f57b18f8c34c180640e34cca4d041c",
            "original_input": {
              "labels": [
                " audit",
                " AUDIT",
                " audit",
                "audit",
                "audit",
                " audit"
              ]
            }
          },
          {
            "case": 89,
            "input_sha256": "0960f17b7cc7d77e1f7399bc7a5491e6275521f62fe2e16326bdd9d64b4e98c8",
            "original_input": {
              "labels": [
                " log",
                "LOG",
                " audit"
              ]
            }
          },
          {
            "case": 90,
            "input_sha256": "72df9992e890992e13049300dc0ab947beeca00578cd9d9ade56214e887a0617",
            "original_input": {
              "labels": [
                " AUDIT",
                " log",
                "LOG",
                " audit"
              ]
            }
          },
          {
            "case": 91,
            "input_sha256": "af4f0d6d606a63cba92acbc9d3135e88fcd6f46c5ef6d51586cfea5b3d8245d1",
            "original_input": {
              "labels": [
                "AUDIT",
                " audit",
                "AUDIT",
                " trace",
                "LOG",
                "trace",
                " audit",
                " trace",
                "audit",
                "TRACE",
                " trace",
                " audit"
              ]
            }
          },
          {
            "case": 92,
            "input_sha256": "a4d1efa7b7c97adf5ebf57e2d6b471e37756b35231d9515b7b5361dba770fe1b",
            "original_input": {
              "labels": [
                "AUDIT",
                "TRACE",
                "TRACE",
                " audit",
                "TRACE",
                "AUDIT",
                "log",
                "LOG",
                "TRACE",
                "trace",
                "log",
                " trace"
              ]
            }
          },
          {
            "case": 94,
            "input_sha256": "3da9158d1ee68070caf505c736fa0ed63afc342c1fb56b922d3a909b02948e57",
            "original_input": {
              "labels": [
                "TRACE",
                "LOG",
                " trace",
                "LOG",
                "audit",
                "LOG",
                "AUDIT",
                " trace",
                "TRACE"
              ]
            }
          },
          {
            "case": 95,
            "input_sha256": "08eeae052438f862d068fe460afef0e4dfede77e9a3d63c371494de45c97d22f",
            "original_input": {
              "labels": [
                "AUDIT",
                "log",
                "log",
                "LOG",
                "LOG"
              ]
            }
          },
          {
            "case": 96,
            "input_sha256": "1e9c41b878238cf8cfe2def6b6616aaaaf632a20be484d98530d02a652c0d8c4",
            "original_input": {
              "labels": [
                "AUDIT",
                "log",
                "log",
                "LOG",
                "LOG",
                "log"
              ]
            }
          }
        ],
        "reproduction": {
          "attempted": 2,
          "reproduced": 2
        }
      }
    ],
    "input_corpus_sha256": "02d9cd70a23cc80d658ed9665b2366fcfd98d7bb6c44055f71c5b4e53b73878e",
    "methods": {
      "generation": 64,
      "mutation": 32,
      "state_generation": 0
    },
    "observations_sha256": "eacab15a0d63c0826e730334312c4b8d3d7047299cd79de68fee837ca84163db",
    "peak_rss_bytes": 53100544,
    "profile": "bundled_educational",
    "python": "3.13.5",
    "results": [
      {
        "check_id": "label_set",
        "evidence_ids": [
          "L001",
          "L003"
        ],
        "label": "정규화한 표시 이름",
        "status": "fail",
        "tested": 85
      },
      {
        "check_id": "input_rejection",
        "evidence_ids": [
          "L002"
        ],
        "label": "형식 오류 입력 거부",
        "status": "pass",
        "tested": 11
      }
    ],
    "run_id": "c4d2093ec82648e2bfbe9f551ffb69fb",
    "runtime_os": "Linux",
    "seed": 42,
    "source_kind": "educational_model",
    "status": "completed",
    "target_id": "parser",
    "target_version": "v1",
    "total_elapsed_seconds": 0.10311665799963521,
    "unique_findings": 1,
    "valid": 85,
    "valid_ratio": 0.8854166666666666,
    "violations": 73
  },
  "output_sha256": "c07fd48fc5f11b0c53bd0be5fb3574d66cf76d665ba52c4969e78b9d5ea13999",
  "stop_requested": 0
}
```
