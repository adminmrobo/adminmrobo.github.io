# adminmrobo.github.io

ahnboat lab 연구실 해설의 전체 목록입니다. 주소: https://adminmrobo.github.io/

- `index.html` — 분야별 해설 목록
- `sitemap.xml` — 구글 서치 콘솔에 제출하는 주소 목록(한국어 원본 페이지, 언어판끼리 hreflang으로 이음)
- `sitemap_i18n.xml` — 외국어판(en·zh·ja·uz·ru·vi) 주소 목록. 열어 보고 살아 있는 것만 넣음
- `robots.txt` — 검색 로봇 안내(두 사이트맵 주소)
- `scripts/build_site.py` — 위 세 파일을 다시 만드는 도구

다시 만들기: `python3 scripts/build_site.py <ahnboat_lab_cover_status 폴더>`

## 자동 갱신

관리 페이지(`ahnboat_lab_cover_status`)의 목록이 바뀌면 `.github/workflows/build.yml`이 15분 간격 확인에서 알아채고 다시 만듭니다. 바로 돌리려면 Actions → 해설 목록·사이트맵 만들기 → Run workflow.
