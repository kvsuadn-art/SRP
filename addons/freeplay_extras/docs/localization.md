# Названия в спавнере (локализация)

Проверка: `python3 -I tools/loc_check.py [--csv файл]` — для каждой записи `spawn_list.ltx` берёт `inv_name` (через родительские
секции) и ищет строку в таблицах rus/eng. Слои: оригинал (`CSOGSM/original/configs`, только для чтения) < `gamedata` SRP < аддон.

Генерация: `python3 -I tools/loc_fill.py` пишет `gamedata/configs/text/<язык>/fp_names.xml` (rus, eng; в cz/fra/ger/hg/ita/pol/spa — копия eng,
как и у `fp_extras.xml`). Тексты — в таблицах `IDS` и `SECT` внутри скрипта; оригинальные таблицы не трогаются, id не дублируются.

- Настоящие id (`st_af_mica_name`, `mutant_*` …) определяются под своим id: имя видно и в инвентаре.
- `inv_name`, которые не являются id (`"dead rat"`, `Document`, `Mounted Weapon`) и записи без `inv_name` получают имя
  только для спавнера: `fp_n_<секция>`. `ui_cheat_main.item_name` сначала ищет `fp_n_<секция>`, затем `inv_name`, затем саму секцию.
- Имена, придуманные по секции/модели, помечены `# guess` в `loc_fill.py`.
- В оригинале нет английских таблиц `st_items_*` — их даёт SRP; недостающие дописывает `fp_names.xml`.
- Не покрыто: мобы, NPC и объекты (около 600 записей) — у них нет `inv_name`, в списке показывается id секции.
