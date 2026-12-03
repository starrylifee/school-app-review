# 수업 앱 점검 · Codex 스킬

교사가 만든 HTML이나 웹앱 프로젝트를 열고, 그 앱이 실제로 받는 정보와 저장·전송 방식을 확인합니다. 확인한 내용으로 이용약관과 개인정보 처리방침을 만들고 앱 하단에 연결합니다. 학교에서 쓸 때 살필 내용은 편집할 수 있는 한글 문서(HWPX)와 인쇄용 PDF로 정리합니다.

가상의 과학 퀴즈로 생성한 체크리스트를 먼저 볼 수 있습니다. 실제 학교의 승인이나 심의 결과를 기입하지 않은 연습용 문서입니다. [예시 HWPX](examples/quiz-review.hwpx) · [예시 PDF](examples/quiz-review.pdf)

## 연수생이 시작하는 방법

1. Codex에 다음과 같이 입력해 스킬을 설치합니다.

   ```text
   $skill-installer https://github.com/starrylifee/school-app-review/tree/main/school-app-review 에 있는 school-app-review 스킬을 설치해 줘.
   ```

2. 다음 대화에서 수업에 쓸 HTML 또는 프로젝트 폴더를 열고 아래처럼 요청합니다.

   ```text
   $school-app-review 이 폴더의 퀴즈 앱을 읽어 줘. 입력·저장·외부 전송 방식을 확인해 이용약관과 개인정보 처리방침을 앱 아래에 넣고, 학교에서 사용할 때 확인할 체크리스트를 HWPX와 PDF로 만들어 줘. 확인할 수 없는 운영 정보는 표시해 줘.
   ```

3. 원래 앱에서 가상의 답 하나를 골라 두 안내문을 각각 열어 봅니다. 생성된 한글 체크리스트에서 내 앱의 점검 질문 하나를 직접 고쳐 쓰고, 확인 방법·증거·판단을 채웁니다. 학교에 제출할 때는 운영자 미확인 사항과 학교 검토란을 보완합니다.

파일 생성에는 Python 3.9 이상, ReportLab, 한글을 표시할 수 있는 글꼴이 필요합니다. ReportLab이 없으면 해당 Python 환경에서 `python -m pip install reportlab`로 설치합니다. 사용 가능한 한글 글꼴을 생성기에 지정할 수 있습니다. [스킬 지침과 생성 명령](school-app-review/SKILL.md) · [가상 퀴즈의 입력 예시](school-app-review/examples/quiz-review.json)

이 스킬의 체크리스트는 교육부 공통 기준을 참조해 만든 연수용 작성 서식입니다. 각 항목의 근거를 확인하고 심의·선정하는 주체는 학교입니다. [기준과 출처](school-app-review/references/school-review.md)
