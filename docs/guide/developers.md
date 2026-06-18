# 기여 가이드라인

저희 프로젝트에 기여해 주시려는 관심에 감사드립니다. 버그 리포트, 새로운 기능, 수정사항 또는 추가 문서 등 어떤 것이든, 저희는 커뮤니티의 피드백과 기여를 매우 소중하게 생각합니다.

버그 리포트나 기여사항을 제출하기 전에 이 문서를 읽어보시기 바랍니다. 이는 귀하의 버그 리포트나 기여에 효과적으로 대응하는데 필요한 모든 정보를 확보하기 위함입니다.

## 버그/기능 요청 보고

GitHub 이슈 트래커를 통해 버그를 보고하거나 기능을 제안하실 수 있습니다.

이슈를 제출할 때는 기존의 열린 이슈나 최근에 닫힌 이슈를 확인하여 다른 사람이 이미 보고한 사항이 아닌지 확인해 주시기 바랍니다. 가능한 한 많은 정보를 포함해 주시기 바랍니다. 다음과 같은 세부사항이 매우 유용합니다:

* 재현 가능한 테스트 케이스나 단계별 설명
* 사용 중인 코드 버전
* 버그와 관련된 수정사항
* 환경이나 배포에 관한 특이사항

## Pull Request를 통한 기여
Pull Request를 통한 기여는 매우 환영합니다. Pull Request를 보내기 전에 다음 사항을 확인해 주시기 바랍니다:

1. *main* 브랜치의 최신 소스로 작업하고 있는지 확인
2. 다른 사람이 이미 해당 문제를 해결하지 않았는지 기존의 열린 Pull Request와 최근 병합된 Pull Request를 확인
3. 중요한 작업의 경우 이슈를 열어 논의 - 귀하의 시간이 낭비되는 것을 원치 않습니다.

Pull Request를 보내실 때는:

1. 저장소를 포크합니다.
2. 소스를 수정합니다; 기여하시는 특정 변경사항에 집중해 주세요. 모든 코드의 서식을 재지정하면 귀하의 변경사항에 집중하기 어려울 수 있습니다.
3. 로컬 테스트와 포맷팅이 통과하는지 확인합니다. `npm run vet-all`을 실행하여 확인할 수 있습니다 (Python이 설치되어 있어야 하며 `pip install -r pytest_requirements.txt`를 실행하여 설정해야 함).
4. 명확한 커밋 메시지를 사용하여 포크에 커밋합니다.
5. Pull Request를 보내고, Pull Request 인터페이스의 기본 질문에 답변합니다.
6. Pull Request에서 보고된 자동화된 CI 실패에 주의를 기울이고 대화에 참여합니다.

GitHub는 [저장소 포크하기](https://help.github.com/articles/fork-a-repo/)와
[Pull Request 생성하기](https://help.github.com/articles/creating-a-pull-request/)에 대한 추가 문서를 제공합니다.

## 기여할 작업 찾기
기존 이슈를 살펴보는 것이 기여할 내용을 찾는 좋은 방법입니다. 저희 프로젝트는 기본적으로 GitHub의 기본 이슈 라벨(enhancement/bug/duplicate/help wanted/invalid/question/wontfix)을 사용하므로, 'help wanted' 이슈를 살펴보는 것이 좋은 시작점이 될 수 있습니다.

## 보안 이슈 알림
이 프로젝트에서 잠재적인 보안 이슈를 발견하신 경우, [취약점 보고 페이지](http://aws.amazon.com/security/vulnerability-reporting/)를 통해 AWS/Amazon Security에 알려주시기 바랍니다. 공개 GitHub 이슈를 생성하지 **마십시오**.

## 라이센싱

프로젝트의 라이센싱에 대해서는 [LICENSE](https://github.com/AXonMastery/ax-on-mastery/blob/main/LICENSE) 파일을 참조하시기 바랍니다. 귀하의 기여에 대한 라이센싱 확인을 요청할 것입니다.
