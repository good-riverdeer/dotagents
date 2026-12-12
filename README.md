# dotagents

개인 AI 코딩 에이전트(Claude Code, Codex 등) 설정의 정본(source of truth) 저장소입니다.
스킬, 공통 지침, Claude Code 프로젝트 설정을 한곳에서 관리합니다.

## 구성

| 경로 | 내용 |
|---|---|
| `.agents/AGENTS.md` | 모든 에이전트 공통 지침 |
| `.claude/CLAUDE.md` | `.agents/AGENTS.md`를 가리키는 symlink |
| `.agents/skills/<name>/` | 이 저장소가 직접 관리하는 스킬 원본 |
| `.claude/skills/<name>` | `.agents/skills/<name>`을 가리키는 상대 symlink (Claude Code가 읽는 위치) |
| `.claude/settings.json` | 프로젝트 공유 설정: 플러그인, marketplace, statusLine |
| `.claude/statusline.sh` | statusLine 스크립트 |
| `scripts/validate.py` | 스킬 frontmatter 등 구성 검증 (CI에서도 실행) |
| `.github/workflows/` | 검증과 외부 스킬 주간 업데이트 워크플로 |
| `skills-lock.json` | 예외적으로 standalone으로 설치한 스킬의 출처와 해시 (`npx skills`가 관리) |
| `plugins-lock.json` | Claude Code와 Copilot에 설치할 승인 플러그인 목록 |
| `scripts/sync-agent-plugins.py` | 승인 플러그인을 두 에이전트에 동기화하는 스크립트 |

### 스킬 목록

| 스킬 | 관리 방식 |
|---|---|
| `git-branch-convention` | 직접 관리 |
| `python-backend-engineering` | 직접 관리 |
| `sonarqube-community-scan` | 직접 관리 |
| `find-skills` | 외부 standalone 스킬. `skills-lock.json`에 출처 기록 |
| `frontend-slides` | 승인 플러그인 (`plugins-lock.json`) |

`orca-cli`, `orca-computer-use`, `orchestration`은 Orca가 별도로 관리하므로 이 저장소의 관리 대상이 아니다.

## 새 스킬 추가

1. `.agents/skills/<name>/SKILL.md`를 만든다. frontmatter에 `name`과 `description`이 필요하다.
2. Claude Code용 symlink를 만든다.
   ```bash
   ln -s ../../.agents/skills/<name> .claude/skills/<name>
   ```
3. 위 표에 한 줄 추가한다.

## 플러그인

`.claude/settings.json`의 `enabledPlugins`가 활성화할 플러그인을 선언하고, `extraKnownMarketplaces`가 기본 제공이 아닌 marketplace를 등록한다.
승인된 외부 플러그인은 `plugins-lock.json`이 Claude Code와 Copilot 모두의 정본으로 관리한다.
이 저장소를 연 Claude Code는 아래 세 플러그인만 활성화한다.

```text
/plugin marketplace add https://github.com/zarazhangrui/frontend-slides.git
/plugin install frontend-slides@frontend-slides
/plugin marketplace add DietrichGebert/ponytail          # ponytail marketplace (한 번만)
/plugin install superpowers@claude-plugins-official
/plugin install ponytail@ponytail
```

`claude-plugins-official`은 Claude Code 기본 marketplace라서 별도 등록이 필요 없다.
`frontend-slides`는 Claude와 Copilot 모두에 승인된 외부 스킬로 관리하며, `plugins-lock.json`에 출처를 기록한다.

### 설치 시점의 버전 기록

플러그인은 설정 파일로 버전을 고정할 수 없으므로 `plugins-lock.json`에 출처와 버전을 기록한다.
아래 표는 참고용 스냅샷이다. `sync-agent-plugins.py`는 버전을 고정하지 않고 최신 버전을 설치하므로, lock의 `version`과 `gitCommitSha`는 기록용이다.

| 플러그인 | 버전 | git commit |
|---|---|---|
| `frontend-slides@frontend-slides` | 2.1.0 | `9906a34d640d2111f724544cbc50f7f130569ae1` |
| `superpowers@claude-plugins-official` | 7.1.0 | `522986dabe61efd8bee711a6ffe30df679cf6195` |
| `ponytail@ponytail` | 5.4.0 | `4b36f09c2754e7663f93afe1ee8b79b684e59356` |

Copilot은 별도 `.copilot/` 설정을 만들지 않고, 저장소 루트의 `.agents/` 스킬과 공통 플러그인 목록을 사용한다.
동기화 결과를 먼저 확인한 뒤 적용하려면:

```bash
uv run scripts/sync-agent-plugins.py
uv run scripts/sync-agent-plugins.py --apply
```

## statusLine

`.claude/settings.json`이 `.claude/statusline.sh`를 가리킨다. 출력 형식은 `➜ 디렉터리 git:(브랜치) ✗ [모델 컨텍스트%]`이며 `jq`가 필요하다.

이 설정은 이 저장소 안에서 실행한 세션에만 적용된다. 모든 프로젝트에서 쓰려면 글로벌 `~/.claude/settings.json`의 `statusLine.command`를 이 저장소의 스크립트 절대경로로 바꾼다.

## 업데이트 반영

### 외부 설치 스킬

외부 스킬 묶음은 개별 `npx skills` 복사본 대신 승인 플러그인으로 관리한다.
개별 skill 출처가 필요한 예외만 `skills-lock.json`에 남긴다.
직접 만든 스킬(`git-branch-convention`, `python-backend-engineering`, `sonarqube-community-scan`)은 lock 대상이 아니다.

### 플러그인

Claude Code에서 `/plugin update`를 실행한 뒤 아래 명령으로 현재 버전을 확인하고, 위 "설치 시점의 버전 기록" 표를 갱신한다.

```bash
jq -r '.plugins|to_entries[]|.key as $k|.value[]|"\($k) \(.version) \(.gitCommitSha)"' ~/.claude/plugins/installed_plugins.json
```

### GitHub Actions

| 워크플로 | 시점 | 동작 |
|---|---|---|
| `validate.yml` | push(main), PR | `scripts/validate.py` 실행 |
| `update-skills.yml` | 매주 토요일 06:00 KST + 수동 | standalone 스킬과 잠금 파일을 갱신한 뒤 `chore/update-agent-assets` PR 생성 |

`validate.py`가 검사하는 것: 스킬 frontmatter(`name`이 디렉터리명과 일치, `description` 존재 및 1024자 이하), `.claude/skills` symlink의 존재와 유효성, JSON 파일 형식, `skills-lock.json`과 디렉터리 일치, `.claude/settings.json`과 `plugins-lock.json`의 활성 플러그인 일치, SonarQube 토큰 유출.
로컬에서는 `uv run --with pyyaml scripts/validate.py`로 실행한다.

`update-skills.yml`이 PR을 만들려면 저장소 설정(Settings → Actions → General)에서 "Allow GitHub Actions to create and approve pull requests"를 켜야 한다.
플러그인은 설정 파일로 고정·자동 갱신할 수 없어서 워크플로 대상이 아니다.

## 다른 로컬 머신에서 동기화하기

새 머신(또는 다른 머신)을 이 저장소 기준으로 맞추는 절차다. 필요한 CLI는 `git`, `node`(npx), `uv`, 그리고 쓰는 에이전트(`claude`, `copilot`)다.

### 1. 스킬: `skills` CLI로 설치

저장소를 clone하지 않고 GitHub에서 바로 전역(`-g`) 설치한다. 모든 에이전트의 전역 스킬 디렉터리(`~/.agents/skills` 등)에 들어간다.

```bash
npx skills add good-riverdeer/dotagents -l                       # 설치 가능한 스킬 목록만 확인
npx skills add good-riverdeer/dotagents -g -a '*' -s '*' -y      # 전부 설치
npx skills add good-riverdeer/dotagents -g -a '*' -s git-branch-convention -y   # 하나만 설치
```

- 스킬 갱신: `npx skills update -g -y`
- 설치된 스킬 확인: `npx skills list -g`
- 기본 브랜치(`main`)에 머지된 스킬만 설치된다.

### 2. 공통 지침: `AGENTS.md`

`AGENTS.md`는 스킬이 아니라서 `skills` CLI로 설치되지 않는다. clone한 저장소에서 symlink를 건다. 기존 파일이 있으면 먼저 백업한다.

```bash
git clone https://github.com/good-riverdeer/dotagents.git ~/workspace/dotagents
REPO=~/workspace/dotagents
mkdir -p ~/.agents ~/.claude ~/.codex
ln -sf $REPO/.agents/AGENTS.md ~/.agents/AGENTS.md
ln -sf ~/.agents/AGENTS.md ~/.claude/CLAUDE.md
ln -sf ~/.agents/AGENTS.md ~/.codex/AGENTS.md
```

이후에는 `git -C $REPO pull`만 하면 지침이 갱신된다.

### 3. 플러그인과 standalone 스킬: 동기화 스크립트

clone한 저장소에서 `plugins-lock.json`과 `skills-lock.json` 기준으로 설치한다. 먼저 dry-run으로 명령을 확인한 뒤 적용한다.

```bash
cd $REPO
uv run scripts/sync-agent-plugins.py            # 실행할 명령만 출력
uv run scripts/sync-agent-plugins.py --apply    # 실제 설치
```

설치 안 된 CLI(`claude`, `copilot`)는 건너뛴다. 하나라도 실패하면 종료 코드 1로 끝난다.

### 4. 확인

```bash
uv run --with pyyaml scripts/validate.py     # 저장소 구성 검증
npx skills list -g                           # 전역 스킬
claude plugin list                           # Claude 플러그인
```
