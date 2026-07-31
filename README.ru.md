# Skill bx-dev для Codex

`bx-dev` — самодостаточный skill Codex для разовых сессий разработки в отдельной
сессионной ветке. Он координирует одноразовых субагентов Codex для реализации,
ревью, опционального QA, git-коммитов, создания PR, слияния и очистки.

## Что это

`bx-dev` — skill для рабочего процесса в обычном git-репозитории через Codex. Он
запускает временную сессию разработки, держит работу изолированной в сессионной
ветке, делегирует реализацию и ревью субагентам Codex и помогает вернуть
результат в настраиваемую интеграционную ветку через PR.

Используйте его, когда нужна структурированная сессия разработки вместо одной
прямой правки Codex. Skill особенно полезен для новых функций, багфиксов,
рефакторинга или многошаговых изменений, где вы хотите провести реализацию,
ревью, коммиты и опциональный QA в одном рабочем процессе.

Этот репозиторий не является шаблоном приложения и сам по себе не изменяет ваш
проект. Установка только добавляет skill `$bx-dev` в Codex.

## Как им пользоваться

После установки и перезапуска Codex откройте Codex в репозитории, над которым
хотите работать, и запустите сессию сообщением вроде:

```text
$bx-dev auth-cleanup
```

Затем давайте задачи в том же чате Codex:

```text
fix password reset validation
add tests for the reset token edge cases
push
exit
```

Обычные команды сессии:

- `push` — запускает обнаруженные проверки, отправляет сессионную ветку в
  удаленный репозиторий, создает PR в настроенную интеграционную ветку и
  сливает его, когда проверки push и merge проходят.
- `exit` — завершает сессию: коммитит оставшуюся работу, когда это уместно,
  отправляет в удаленный репозиторий и сливает незапушенные коммиты,
  переключается обратно на настроенную интеграционную ветку, очищает состояние
  сессии и удаляет сессионную ветку, когда это безопасно. Если тесты, создание PR или проверки перед
  слиянием падают, `exit` прерывается и оставляет сессию нетронутой.
- `set dev-server <url>` — сохраняет URL запущенного браузерного приложения для
  QA при использовании `--careful`. Сервер эта команда не запускает.
- `external plan review [--agent ...] [--model ...] [--effort ...]
  [--auto-approve]` — на паузе подтверждения Scout Report запускает одно внешнее
  ревью плана с циклом исправлений. Auto-approve применяет только проверенные
  правки плана; для начала реализации всё равно требуется отдельный `go`.
- `external review [--agent ...] [--model ...] [--effort ...]
  [--auto-approve]` — запускает опциональное внешнее ревью текущей или последней
  завершённой задачи, даже если сессия была запущена без этого флага.
- `external review retry [--agent ...] [--model ...] [--effort ...]
  [--auto-approve]` — явно повторяет failed/uncertain запуск через нового
  reviewer-а и новую provider session. Предыдущий uncertain turn уже мог быть
  тарифицирован.
- `external review skip` — снимает failed/uncertain gate без заявления о
  convergence; `external review cancel` останавливает активный или failed
  запуск. Обе команды сохраняют существующие commits и не сбрасывают рабочие
  файлы.

Поддерживаемые флаги:

- `$bx-dev <topic> --careful` — добавляет фазу QA после реализации и ревью. Для
  работ с web UI запустите сервер разработки самостоятельно и передайте его URL,
  когда skill запросит его, или позже через `set dev-server <url>`.
- `$bx-dev <topic> --solo --no-plan-approve` — запускает рабочий процесс без
  субагентов; удобно для небольших изменений. Solo mode пропускает SCOUT, поэтому
  требуется `--no-plan-approve`; сессионная ветка все равно используется, а
  коммит создается при `push`.
- `$bx-dev <topic> --no-review` — пропускает ревью в team mode.
- `$bx-dev <topic>` — запрашивает ваше подтверждение после scout plan перед
  началом реализации (стандартный team workflow).
- `$bx-dev <topic> --no-plan-approve` — пропускает паузу для подтверждения и
  запускает реализацию сразу после scout (прежнее поведение по умолчанию).
- `$bx-dev <topic> --plan-approve` — поддерживается как deprecated no-op для
  обратной совместимости; подтверждение плана уже включено по умолчанию.
- `$bx-dev <topic> --no-sop` — использует обычное слияние PR вместо squash merge
  по умолчанию при `push`.
- `$bx-dev <topic> --base-branch NAME` — использует `NAME` как интеграционную
  ветку этой сессии. Встроенное значение по умолчанию — `main`; ветка должна
  уже существовать как `origin/NAME`.
- `$bx-dev <topic> --sop` — поддерживается только для обратной совместимости;
  squash уже используется по умолчанию.
- `$bx-dev <topic> --external-review` — после обычного task commit и
  первоначального QA запускает read-only ревью через внешний agent CLI.
  Внешнее ревью работает только в team mode и несовместимо с `--solo`.
- `--agent claude|codex|kimi|opencode`, `--model MODEL` и `--effort LEVEL`
  выбирают внешнего ревьюера. При запуске сессии эти селекторы требуют
  `--external-review`; пропущенные значения берутся из встроенных defaults для
  каждого CLI.
- `--auto-approve` вместе с `--external-review` автоматически применяет только
  независимо подтверждённые исправления. По умолчанию findings подтверждаются
  вручную; автоматический цикл делает паузу перед 11-м turn.

Сообщения `$bx-dev` — это промпты Codex, а не терминальные команды. Запускайте
терминальные команды только там, где README явно показывает shell-фрагменты.

## Что происходит в сессии

На верхнем уровне `bx-dev`:

1. Проверяет, что текущий репозиторий достаточно чистый для старта.
2. Определяет интеграционную ветку (`main` по умолчанию), проверяет, что она
   существует в `origin`, затем создает от нее сессионную ветку.
3. Сохраняет состояние сессии в `.bx-dev/<session-id>/` в целевом репозитории.
4. Для каждой задачи просит субагентов реализации и ревью работать на ветке,
   если не используется `--solo`.
5. Создает conventional commits для завершенной работы. В team mode это
   происходит после каждой завершенной задачи; в режиме `--solo`
   незакоммиченные изменения коммитятся, когда вы вызываете `push`.
   При включённом внешнем ревью каждая итерация одобренных исправлений получает
   отдельный дополнительный commit, после чего новый HEAD ревьюится повторно.
6. На `push` запускает доступные проверки, отправляет сессионную ветку в
   удаленный репозиторий, открывает PR в настроенную интеграционную ветку и
   сливает его по рабочему процессу skill-а, если проверки проходят.
7. На `exit` пытается завершить любую незавершенную работу, провести ее через те
   же проверки, переключиться на настроенную интеграционную ветку и очистить
   состояние сессии. Если проверка падает, сессия сохраняется, чтобы вы могли
   исправить проблему и попробовать снова.

Сессия пишет обычные git-коммиты и состояние `.bx-dev/` в репозитории, где вы ее
запускаете.

## Когда не стоит использовать

Используйте обычное редактирование Codex, когда изменение крошечное, чисто
локальное или не требует процесса с веткой и ревью. Не используйте `bx-dev` в
репозитории, где нет `git`, `origin` и `main`, если вы не готовы сначала их
настроить.

## Содержимое

```text
skills/bx-dev/                         Папка Codex skill для установки
skills/bx-dev/SKILL.md                 Главная точка входа skill-а
skills/bx-dev/docs/                    Внутренние документы, используемые skill-ом
skills/bx-dev/templates/               Внутренние шаблоны промптов для субагентов
skills/bx-dev/skill-library/           Внутренние переиспользуемые support skills
```

## Требования

- Codex runtime с доступными инструментами субагентов для team mode. `--solo
  --no-plan-approve` можно использовать без субагентов.
- `git`
- `jq`
- Git-репозиторий с `origin` и `main`
- Чистый worktree при старте сессии. Если в целевом репозитории уже есть
  незакоммиченные изменения, skill останавливается вместо того, чтобы гадать,
  что относится к сессии.
- Интеграционная ветка в `origin`. По умолчанию используется `main` из
  `skills/bx-dev/config/session-defaults.json`, либо можно выбрать ветку для
  отдельной сессии через `--base-branch NAME`. bx-dev не создает отсутствующую
  базовую ветку.
- Аутентифицированный GitHub CLI `gh` для `push`, создания PR и процессов
  слияния PR. Локальную работу можно установить и начать без `gh`, но для
  `push` он нужен, а для `exit` он нужен, когда есть незапушенные коммиты.

Опциональные QA-сценарии и браузерная автоматизация, например `--careful`, могут
требовать дополнительных локальных инструментов в целевом репозитории. Для web UI
QA вы запускаете сервер разработки самостоятельно; `bx-dev` только сохраняет URL
для QA-фазы.

Для опционального внешнего ревью должен быть установлен и аутентифицирован
выбранный CLI: `claude`, `codex`, `kimi` или `opencode`. Встроенный default —
Codex с моделью `gpt-5.6-sol` и effort `medium`; для Claude, Kimi и OpenCode
настроены собственные defaults в
`skills/bx-dev/config/external-review-defaults.json`. Provider вызывается
read-only только из persistent reviewer subagent. Сырые findings остаются в
нём; основной Lead получает лишь компактные запросы на approval и commit.
Fallback между providers и автоматический retry неопределённого turn запрещены.
Используйте явный `external review retry` либо снимите gate через
`external review skip` / `external review cancel`. Retry всегда создаёт новую
provider session; skip и cancel не принимают options. On-demand команды
используют manual approval, если именно эта команда не содержит
`--auto-approve`. При смене `--agent` пропущенные model/effort берутся из
встроенных defaults нового CLI, а не из конфигурации предыдущего CLI.

Те же установленные CLI поддерживают одноразовый `external plan review` на
обычной паузе подтверждения Scout Report в team mode. У команды нет стартового
флага, и она не включает ревью следующих планов. Одобренные findings создают
полную новую версию Scout Report, которая повторно проверяется в той же provider
session. Отклонения пользователя и внутреннего verifier-а передаются в
последующие turns этого запуска, чтобы finding не повторялся без новых оснований.
При ошибке сохраняется последний валидный план, а реализация всегда ждёт явного
`go`.

Обычные тесты никогда не вызывают provider. Для явного, потенциально платного
end-to-end smoke-теста одного установленного и аутентифицированного CLI
запустите:

```text
BX_DEV_LIVE_EXTERNAL_REVIEW=1 python3 skills/bx-dev/scripts/live_external_review_smoke.py --agent codex
```

Замените `codex` на один выбранный provider при необходимости. Harness создаёт
временный Git-репозиторий, имеет ограниченный timeout и исключён из стандартного
test discovery и CI. Подробности — в `skills/bx-dev/docs/EXTERNAL-REVIEW.md`.

Никакой внешний трекер задач, внешний сервис памяти, мост обмена сообщениями или
небандловый пакет шаблонов агентов не требуется.

## Установка

Устанавливайте `bx-dev` как один Codex skill. Цель установки — вся папка
`skills/bx-dev/`, а не только `SKILL.md` и не корень репозитория.

Папка намеренно самодостаточная:

```text
bx-dev/
  SKILL.md
  config/
  docs/
  templates/
  skill-library/
```

Эти внутренние папки являются частью skill-а. `SKILL.md` читает их через
относительные пути вроде `docs/...`, `templates/...` и `skill-library/...`.
Вы устанавливаете это как одну папку skill-а; встроенные support skills отдельно
устанавливать не нужно.

### 1. Клонируйте репозиторий

Выберите стабильное место для локальной копии. В этих примерах используется
`$CODEX_HOME`, который по умолчанию равен `~/.codex`:

```bash
export CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
git clone https://github.com/bish-x/bx-dev-skill.git "$CODEX_HOME/bx-dev-skill"
export BX_DEV_BUNDLE="$CODEX_HOME/bx-dev-skill"
```

Если вы склонировали репозиторий в другое место, укажите этот путь в
`BX_DEV_BUNDLE`:

```bash
export BX_DEV_BUNDLE="/path/to/bx-dev-skill"
```

### 2. Установите папку skill-а

Создайте директорию Codex skills и сделайте ссылку на всю устанавливаемую папку
skill-а:

```bash
mkdir -p "$CODEX_HOME/skills"
ln -sfn "$BX_DEV_BUNDLE/skills/bx-dev" "$CODEX_HOME/skills/bx-dev"
```

Эта единственная ссылка и есть установка. Папки `docs/`, `templates/` и
`skill-library/` остаются внутри `$CODEX_HOME/skills/bx-dev/`.

Если вы не хотите использовать символические ссылки, вместо этого скопируйте всю
папку:

```bash
mkdir -p "$CODEX_HOME/skills"
cp -R "$BX_DEV_BUNDLE/skills/bx-dev" "$CODEX_HOME/skills/"
```

### 3. Проверьте установку

Запустите эти проверки перед стартом Codex:

```bash
test -f "$CODEX_HOME/skills/bx-dev/SKILL.md"
test -f "$CODEX_HOME/skills/bx-dev/docs/CODEX-ORCHESTRATION.md"
test -f "$CODEX_HOME/skills/bx-dev/docs/MERGE-PROTOCOL.md"
test -f "$CODEX_HOME/skills/bx-dev/docs/EXTERNAL-REVIEW.md"
test -f "$CODEX_HOME/skills/bx-dev/docs/EXTERNAL-PLAN-REVIEW.md"
test -f "$CODEX_HOME/skills/bx-dev/templates/agents/bx-dev-merger.md"
test -f "$CODEX_HOME/skills/bx-dev/templates/agents/bx-dev-external-reviewer.md"
test -f "$CODEX_HOME/skills/bx-dev/templates/agents/bx-dev-external-plan-reviewer.md"
test -f "$CODEX_HOME/skills/bx-dev/scripts/external_review.py"
test -f "$CODEX_HOME/skills/bx-dev/config/external-review-defaults.json"
test -f "$CODEX_HOME/skills/bx-dev/config/session-defaults.json"
test -f "$CODEX_HOME/skills/bx-dev/skill-library/INDEX.md"
test -f "$CODEX_HOME/skills/bx-dev/skill-library/architecture/ddd/SKILL.md"
```

Если каждая команда завершается успешно, перезапустите Codex. После этого skill
должен быть доступен как `$bx-dev`.

Запускайте `$bx-dev` из репозитория, над которым он должен работать, а не из
checkout-а `bx-dev-skill`.

### Обновление

Если вы установили skill через symlinks, обновите checkout и перезапустите
Codex:

```bash
cd "$BX_DEV_BUNDLE"
git pull
```

Если вы скопировали папку вместо символической ссылки, после `git pull` снова
скопируйте содержимое папки:

```bash
rsync -a "$BX_DEV_BUNDLE/skills/bx-dev/" "$CODEX_HOME/skills/bx-dev/"
```

### Чего не делать

Не копируйте только `SKILL.md`. Не раскладывайте `docs/`, `templates/` или
`skill-library/` по папкам верхнего уровня в `$CODEX_HOME`. Это внутренние
ресурсы skill-а `bx-dev`, и они должны оставаться внутри установленной папки
`bx-dev/`.

Support skills в `bx-dev/skill-library/` — это встроенные справочные материалы.
Они включены, чтобы `bx-dev` мог указывать агентам на переиспользуемые рабочие
процессы без зависимости от приватных локальных файлов. Они внутренние для этого
публичного бандла `bx-dev`, если только вы намеренно не переиспользуете их
где-то еще.

Большинство ролевых промптов `bx-dev` находятся прямо в
`skills/bx-dev/SKILL.md`. В `skills/bx-dev/templates/agents/` находятся
встроенные шаблоны для Merger, внешнего code reviewer и внешнего plan reviewer.

## Библиотека skills

Репозиторий включает 105 уникальных support skills, сгруппированных по
назначению:

- `skills/bx-dev/skill-library/architecture/` — 1 skill
- `skills/bx-dev/skill-library/backend/` — 12 skills
- `skills/bx-dev/skill-library/documents/` — 1 skill
- `skills/bx-dev/skill-library/engineering/` — 6 skills
- `skills/bx-dev/skill-library/frontend/` — 13 skills
- `skills/bx-dev/skill-library/general/` — 16 skills
- `skills/bx-dev/skill-library/marketing/` — 37 skills
- `skills/bx-dev/skill-library/review-qa/` — 12 skills
- `skills/bx-dev/skill-library/system/` — 7 skills

`skills/bx-dev/skill-library/references/` содержит общие публичные справочные
документы, используемые скопированными skills. Это не категория skills.

См. `skills/bx-dev/skill-library/INDEX.md` как роутер категорий, файл `INDEX.md`
каждой категории для описаний отдельных skills и
`skills/bx-dev/skill-library/MANIFEST.md` для плоского инвентаря.
