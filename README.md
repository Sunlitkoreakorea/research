# 개인연구

이서준의 개인연구 포트폴리오. https://sunlitkoreakorea.github.io/research/

- 첫 화면(`index.html`)은 `papers.json`을 읽어 카드로 보여준다. 가장 최근 연구가 크게, 나머지는 격자로.
- 연구마다 폴더 하나(`<slug>/`): `paper.pdf`, 쪽 그림 `pages/pNN.webp`, 표지 `cover.webp`, 공유 미리보기 `og.png`, 보기 화면 `index.html`.

## 새 연구 올리기

```
python -I tools/build.py "PDF 경로" --slug 영문-폴더명 --date YYYY-MM-DD --type "연구보고서" --title "제목" --sub "부제" --fig "숫자|설명"
```

`--fig`는 카드에 보일 핵심 수치(0~3개, 생략 가능). 같은 slug로 다시 돌리면 PDF와 그림만 새로 만든다.
보기 화면 틀(`tools/viewer.html`)을 고친 뒤에는 `python -I tools/build.py --rebuild-all`.

필요: Python, `pymupdf`, `Pillow`.
