# CADView v0.2

FreeCAD + local LLM-based natural-language CAD viewer and generator.
Runs entirely locally with no API costs. Copy this folder to another Windows PC
and run it as-is.

License: MIT (자체 코드), 번들 구성요소는 각자 라이선스 - `LICENSE` 참고

> **사용법은 [사용법.md](사용법.md) 하나만 보면 됩니다.**
> 이 README는 폴더 구조/기술 참고용입니다.

## v0.2 주요 리뉴얼 기능

- **3단 패널 구조 (`1024×768` 호환, `F11` 전체 화면)**
- **경량 등각(Isometric) 와이어프레임 미리보기**: LLM 서버 없이도 CAD 파일 요약과 도면 박스를 즉시 표시
- **15개국어 & 5종 테마 & 8px 라운드 버튼** (다크 · 노드 오로라 · 웜 차콜 · 세피아 · 라이트)
- **무창 실행 (`Start_GUI.vbs`) & `logs/` 파일 로깅**, 50ms 고속 포트 탐지로 1~2초 내 실행

## 폴더 구조

```text
CADView/
  main.py                 GUI 진입점
  requirements.txt        pip 의존성 (PyQt6, requests)
  core/
    config.py             경로/포트 등 설정값
    llm_client.py          로컬 llama-server 호출
    freecad_bridge.py      FreeCADCmd 실행/결과 처리
  gui/
    main_window.py         PyQt6 메인 창
  freecad_macro/
    build_from_json.py     FreeCADCmd가 실행하는 빌드 스크립트
  scripts/
    start_llm_server.bat    로컬 LLM 서버 기동
    start_freecad_gui.bat   포터블 FreeCAD + FreeCAD AI 애드온 실행
    prepare_usb.bat         (개발 PC 전용) llm/, freecad/ 채우기
  llm/                      llama-server.exe + 모델 위치
  FreeCAD_<version>-Windows-x86_64.../  포터블 FreeCAD 본체 (직접 배치)
  freecad_user/Mod/freecad-ai/          FreeCAD AI 애드온
                            (--module-path로 로드, %APPDATA% 미사용)
```

## 사용 방법 2가지

1. **FreeCAD AI 애드온 (권장)**: `scripts\start_freecad_gui.bat`로
   포터블 FreeCAD를 띄우면 "FreeCAD AI" 워크벤치가 바로 보임.
   Preferences → FreeCAD AI 에서 Provider를 `Custom`으로,
   Base URL을 `http://127.0.0.1:8038/v1`(기존 로컬 모델들)
   또는 `http://127.0.0.1:8090/v1`(CADView 전용 FunctionGemma)로
   설정하면 채팅창에서 자연어로 CAD 모델링 가능.
2. **CADView 자체 GUI (headless 자동화용)**: 아래 "준비/실행"
   절차대로 `python main.py` 실행. FreeCADCmd.exe를 간접 호출해
   박스/원기둥 등 간단한 형상만 빠르게 생성.

## 준비 (최초 1회)

1. FreeCAD 공식 GitHub Releases에서 **portable(7z, 인스톨러
   아님)** 빌드를 받아 압축을 풀고, 그 폴더를
   이 프로젝트 루트에 그대로 둔다 (안에 `bin\FreeCADCmd.exe`가
   있어야 함).
2. `scripts\prepare_usb.bat <llama-server 빌드 폴더> <모델 .gguf 경로>`
   실행 → `llm\`에 서버+모델을 복사한다.
3. `python -m venv .venv` 후 `.venv\Scripts\pip install -r
   requirements.txt` 로 파이썬 의존성을 설치한다.

포터블 FreeCAD를 쓰므로 대상 PC에는 **FreeCAD 설치가 전혀
필요 없다** (폴더째 복사만 하면 됨).

## 실행

1. `scripts\start_llm_server.bat` 로 로컬 모델 서버를 띄운다.
2. `python main.py` 로 GUI를 실행한다.
3. 자연어로 원하는 형상을 입력한다.
   예: "길이 120mm 두께 10mm 판 만들어줘"
4. 생성된 FreeCAD 문서(.FCStd)가 `output\` 폴더에 저장된다.

## 다른 PC로 옮기기 (USB 배포)

`CADView` 폴더 전체를 복사하면 된다. `llm\`에 서버+모델,
프로젝트 루트에 포터블 FreeCAD가 이미 들어있으므로 대상 PC에는
파이썬(+가상환경) 설치만 있으면 된다.

## 크레딧

비전/대화 워크벤치는 [ghbalf/freecad-ai](https://github.com/ghbalf/freecad-ai)
(LGPL-2.1)를 그대로 사용합니다. CADView 자체는 이 애드온과
포터블 FreeCAD, 로컬 llama.cpp 서버를 연결하는 얶은 랩퍼/GUI입니다.

## 코딩 규칙

- 파일당 300라인 이하, 줄당 80자 이하
- 기능 단위 모듈 분리
- 작업 완료 시 `work_log\`에 날짜별 기록 추가
- GUI는 PyQt6 사용
