# 인스타 릴스 자동 게시 세팅 (Instagram API)

- 작성일: 2026-10-07
- 목적: 힉스필드로 만든 릴스를 Claude가 **공식 Instagram API**로 자동 게시 (AI 라벨 자동 ON)
- 스킬: `.claude/skills/instagram-auto-post/` (스크립트 `scripts/ig_publish.py`, 1편 게시 파일 `posts/2026-10-07-ep1.json`)
- 관련: [[릴스 원고 재료 - 내 경험과 숫자]]
- 근거: [Meta 콘텐츠 게시 문서](https://developers.facebook.com/docs/instagram-platform/content-publishing) · [AI 라벨 is_ai_generated (2026-06-22 추가)](https://developers.facebook.com/documentation/instagram-platform/changelog)

## 흐름
```
게시 파일(영상 링크+캡션) → dry-run 점검 → 릴스 컨테이너 생성(AI 라벨 ON) → 인스타 처리 대기 → 게시 → 링크 기록
```

## 1회 세팅 체크리스트 (약 30~60분)

- [ ] **① 인스타를 크리에이터 계정으로 전환** — 앱 → 설정 → 계정 유형 및 도구 → 프로페셔널 계정으로 전환 → 크리에이터
- [ ] **② Meta 개발자 계정** — https://developers.facebook.com → 시작하기 (페이스북 계정 로그인 + 휴대폰 인증 필요)
- [ ] **③ 앱 만들기** — 내 앱 → 앱 만들기 → 사용 사례 **"Instagram에서 메시지 및 콘텐츠 관리"** → 앱 이름 `harubogo-reels` → 만들기
  - 화면 이름은 Meta가 자주 바꿔요. 비슷한 "Instagram API" 사용 사례를 고르면 됩니다.
- [ ] **④ 권한 확인** — 사용 사례 → 맞춤 설정 → **"Instagram 로그인을 통한 API 설정"** → 권한에 `instagram_business_basic`, `instagram_business_content_publish` 있는지
- [ ] **⑤ 토큰 발급** — 같은 화면 "액세스 토큰 생성" → **계정 추가** → kim_jade0419 로그인·허용 → **토큰 생성** → 복사
  - "테스터 초대"가 필요하다고 나오면: 앱 역할 → Instagram 테스터에 kim_jade0419 추가 → 인스타 앱(웹) 설정 → 앱 및 웹사이트 → 테스터 초대 수락
- [ ] **⑥ 토큰 저장 (PowerShell)** — 채팅이나 vault에 붙여넣지 말 것
  ```powershell
  Set-Content -Path "$HOME\.ig_token" -Value "여기에_토큰_붙여넣기" -NoNewline
  ```
- [ ] **⑦ 스킬 전역 복사**
  ```powershell
  Copy-Item -Recurse -Force "$HOME\Documents\mynotes\.claude\skills\instagram-auto-post" "$HOME\.claude\skills\"
  ```

## 1편 게시
```powershell
cd $HOME\.claude\skills\instagram-auto-post
python scripts\ig_publish.py --post posts\2026-10-07-ep1.json --dry-run          # 점검
python scripts\ig_publish.py --post posts\2026-10-07-ep1.json --at "2026-10-07 19:30"   # 19:30 게시 (PC 켜두기)
```
또는 Claude Code에서: `인스타 자동 게시 스킬로 1편 dry-run 하고, 통과하면 오늘 19:30에 올려줘`

## 주의
- 토큰은 약 **60일** 유효 → 50일마다 `--refresh-token`
- API 게시 한도: 24시간 50개
- `--at` 예약은 PC가 켜져 있어야 동작 (절전 해제)
- AI 영상은 `is_ai_generated: true` 고정. AI 라벨 거부 시 스크립트가 게시하지 않고 멈춤 (종료 코드 6)
- 앱 심사: 내 계정에만 게시하는 개발 모드는 심사 없이 될 것으로 보임(가정) — ⑤에서 막히면 그 화면 캡처해서 확인

## ✅ 실제로 성공한 방법 (2026-10-07) — Facebook 로그인(페이지 연결) 방식
> 「Instagram 로그인을 통한 API 설정」 메뉴가 앱 화면에 끝까지 나타나지 않아(시크릿 창 포함) 이 방식으로 전환함. 스크립트는 토큰 앞글자(EAA…)로 자동 인식.

1. Meta 앱 `harubogo-reels` (앱 ID 1991443561543410) → 이용 사례 → **Facebook 로그인이 포함된 API 설정** → **Add required content permissions**
2. 페이스북 페이지 **하루보고** 생성 (웹사이트 harubogo.vercel.app) → 설정 → **연결된 계정** → Instagram **@kim_jade0419 연결** (비즈니스 포트폴리오 jade kim에 추가됨)
3. 도구 → **Graph API 탐색기** → Meta 앱 `harubogo-reels` → 권한 `instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement, business_management` → Generate → 현재 페이지/비즈니스/IG만 옵트인
4. ⓘ → 액세스 토큰 도구 → **액세스 토큰 연장**(60일) → 저장
   - 저장은 **숨김 입력 방식**(화면에 `****`만 보임, 한글 섞여도 토큰만 추출):
     ```powershell
     $s = Read-Host "토큰 붙여넣기(화면에 안 보임)" -AsSecureString; $p = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)); $m = [regex]::Match($p,"EAA[A-Za-z0-9]+").Value; if ($m.Length -gt 100) { Set-Content -Path "$HOME\.ig_token" -Value $m -NoNewline -Encoding ascii; "저장 완료: 앞글자 " + $m.Substring(0,3) + " / 길이 " + $m.Length } else { "토큰을 못 찾았어요" }; Remove-Variable s,p,m
     ```
5. `python scripts\ig_publish.py --post posts\<파일>.json --dry-run` → 통과 후 게시

## 게시 기록
- **2026-10-07 1편 게시 완료** — https://www.instagram.com/reel/DeMEw69EpmX/ (AI 라벨 ON, 처리 약 1분)
- **2026-10-08 19:30 2편 게시 완료 (--at 예약)** — https://www.instagram.com/reel/DeOuQmzimre/ (AI 라벨 ON)
- **2026-10-10 21:30 3편 게시 완료 (--at 예약)** — https://www.instagram.com/reel/DeUFlSsFQlJ/ (AI 라벨 ON)
- ~~2026-10-13 21:33 4편 1차 게시 https://www.instagram.com/reel/Deb0KyfihqK/~~ → 배경음 웅 소리로 삭제
- **2026-10-13 21:4x 4편 v2 재게시 완료** — https://www.instagram.com/p/Deb1Ssmil1E/ (AI 라벨 OFF, 배경음 제거 + 완성 딩 효과음)
- **2026-10-14 20:3x 5편 게시 완료 (인스타 앱 직접 업로드 + 앱 음악)** — https://www.instagram.com/p/DeeSBp8obpT/ (AI 라벨 OFF, 하루보고 페이스북 페이지 동시 공유)
- **2026-10-23 21:25 7편 자동 게시 (오토파일럿 1회차, 클라우드 API)** — https://www.instagram.com/reel/De1jZX2gqrX/ (AI 라벨 OFF, 손 실사 + 게스트 모드 화면 실측, 영상 https://d2ol7oe51mr4n9.cloudfront.net/user_3HJnC5CkXHg6AD5BHY10m7yn4pr/f4627284-0acc-479e-be60-272f61b50621.mp4) · 그 회차 노트는 push 403으로 유실 → 10/25 주간 요약에서 복구 기록
- **2026-10-26 21:22 8편 자동 게시 (오토파일럿 2회차, 법인카드 공제 점검 양식)** — https://www.instagram.com/reel/De9RZS0E03H/ (API로 복구 기록)
- **2026-10-28 21:25 9편 자동 게시 (오토파일럿 3회차, 업무일지→보고서 33초, 손 실사 + 게스트 화면)** — https://www.instagram.com/reel/DfCbVxlHAML/ (AI 라벨 OFF) · **10/29 보관 처리(결함본)**
- **2026-10-28 밤 9편 수정판 게시 (화면 잘림 결함본 대체, 삭제 없이 추가 게시)** — https://www.instagram.com/reel/DfCiqNtDDAx/ (AI 라벨 OFF)
- **2026-10-15 6편 게시 완료 (앱 업로드, 음악 없이 올라감)** — https://www.instagram.com/p/Deg61KJIMd2/ (AI 라벨 OFF) · 교훈: 앱에서 「다음」 전에 상단 곡 이름 확인
- ✅ 2026-10-07 토큰 교체 완료 (비즈니스 통합에서 앱 제거 → 재발급 → 60일 확장 → 숨김 입력 저장, dry-run 통과)
- ⏰ **토큰 만료 예정: 약 2026-12-06** → 11월 말에 탐색기에서 재발급·확장 (Claude에게 "인스타 토큰 갱신해줘")
- ⏳ 2026-10-30 10편(자금일보→보고서 37초) jade 승인 후 게시 완료 https://www.instagram.com/reel/DfHcCtDCYqj/ (AI 라벨 OFF) — — 영상 https://d2ol7oe51mr4n9.cloudfront.net/user_3HJnC5CkXHg6AD5BHY10m7yn4pr/c2b344d2-a427-40dc-991d-127d3e15aa83.mp4
- ✅ 2026-11-06 12편(대출 이자 양식, 손 실사 + 가상 화면) jade 승인 후 게시 완료 https://www.instagram.com/reel/DfZdA1MDUqz/ (AI 라벨 OFF, 배경음악 Mixkit 416)
- 2026-11-09 13편(미수금 관리 양식) 게시: https://www.instagram.com/reel/DfhNIoWnYBK/ (media 18115881332033227, AI 라벨 OFF, jade 승인 후 1회)
- 2026-11-11 14편(주간 자금계획 양식) jade 승인 후 API 게시: https://www.instagram.com/reel/DfmUrymgtOR/ (media 17929532757430321, AI 라벨 OFF)
- 2026-11-13 15편(급여명세서 양식 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DfrmkSWgPZn/ (AI 라벨 ON)

- 2026-11-16 16편(업무일지 → 보고서 44초 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DfzNFVRjKjz/ (AI 라벨 ON)
- 2026-11-19 17편(연차 관리대장 양식 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/Df6M2yimbJB/ (AI 라벨 ON)
- 2026-11-20 18편(업무 일정관리 양식 간트차트 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/Df9hKDHD46M/ (AI 라벨 ON)
- 2026-11-23 19편(4대보험 공제 대사 양식 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DgFOYs7AFRI/ (AI 라벨 ON)
- 2026-11-25 20편(카드·현금영수증 부가세 점검 양식 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DgKYfqGB5gc/ (AI 라벨 ON)
- 2026-11-27 21편(근태 연장근로 집계 양식 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DgPj5hKigX7/ (AI 라벨 ON)
- 2026-11-30 22편(업무일지 → 보고서 53초 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DgXbmbHgdX2/ (AI 라벨 ON)
- 2026-12-03 23편(업무용 차량 운행기록부 양식 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/Dgd1MFKhT6k/ (AI 라벨 ON)
- 2026-12-04 24편(법인카드 사용내역서 양식 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/Dghl13PhKS0/ (AI 라벨 ON)
- 2026-12-07 25편(연차 관리대장 양식 · 기한 임박 각도 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DgpVh4Kp7sd/ (AI 라벨 ON)
- 2026-12-09 26편(세금계산서 매입매출 집계 양식 · 12월 마감 점검 각도 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DgufrJdMBYa/ (AI 라벨 ON)
- 2026-12-11 27편(4대보험 공제 대사 양식 · 고지에만 있는 사람 각도 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DgzugE3qD0X/ (AI 라벨 ON)
- 2026-12-14 28편(업무일지 → 보고서 54초 · 결정할 일 각도 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/Dg7bDLOg4c8/ (AI 라벨 ON)
- 2026-12-16 29편(법인 대출 이자 양식 · 내년 상환이 몰리는 달 각도 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DhAeBSPiSc9/ (AI 라벨 ON)
- 2026-12-18 30편(거래처 미수금 관리 양식 · 연말 전 90일 넘긴 미수금 각도 + AI 아바타 첫 장면) jade 승인 후 API 게시: https://www.instagram.com/reel/DhFrOBty2o-/ (AI 라벨 ON)
- ✅ 2026-11-20 토큰 재발급 완료 (권한 6개: 기존 5개 + `instagram_manage_insights`, 60일 확장, PC `~/.ig_token` + 클라우드 Default 환경 네트워크 시크릿 교체, dry-run 통과). ⏰ **다음 만료 예정: 약 2027-01-19** → 1월 초 재발급. 절차는 [[릴스 자동 운영 (오토파일럿) 세팅]] 운영 기록 11/20 참고
