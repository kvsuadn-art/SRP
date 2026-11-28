# Optional Features и Freeplay (проверка совместимости, b63)

Порядок установки: ядро Freeplay (`gamedata/`) -> Optional Features -> аддон `freeplay_extras` (аддон всегда последним).
Метод проверки: каждый файл каждой опции сравнён с файлами ядра и аддона; для файлов, которые мы меняли, сделано трёхстороннее слияние (база = оригинальный SRP, наши правки + правка опции).

## Было опасно, исправлено (файлы опций теперь = ядро + правка опции)

Опции — это полные файлы, они затирали наши правки Freeplay в ядре. Теперь файлы в папках опций содержат и нашу часть.

| Опция | Файл | Что было бы потеряно |
|---|---|---|
| Prefilled Stashes, Prefilled Randomized Stashes | `scripts/escape/esc_quest_line.ltx`, `esc_prisoner_secret.ltx` | блок `sr_idle@fp_arrival` и остальной Freeplay-блок Кордона |
| Sleeping Bag + No Intro Movies | `scripts/bind_stalker.script` | `freeplay_mode.on_new_game`, `fp_news.on_update`, прочие хуки; плюс файл был старой версии SRP (возвращал отключённый колбэк `use_object`). Теперь = ядро + блок выдачи спальника |
| Real Weapon Names | `text/*/srp_strings.xml` | наши строки в `srp_strings.xml` |
| Less Frequent Emissions | `scripts/xr_surge_hide.script` | файл опции — старая версия: локальные `levels_surge_table`/`cur_prop` ломали `fp_surge` (обращается к `xr_surge_hide.levels_surge_table`) и таблицу выбросов Freeplay. Теперь = ядро с `add_prop = 0` (шанс всегда 15%) |
| No Emissions | `scripts/xr_surge_hide.script` | то же. Теперь = ядро, где `surge_can_be_started` всегда возвращает nil (выброс при заходе на уровень не выпадает). Ежедневный выброс от `fp_surge` — отдельный триггер аддона, эта опция его не выключает |

## Не конфликтуют

Feasible Stealth, Move Faster Through Water, No Enemy Map Spots, No Enemy Minimap Spots, No Intro Movies, No NPC Weapon Tossing Upon Death, No Weapon Sway On Strafe, Show Only Ally Map Spots, Smaller Inventory Grids, Transparent Inventory + Smaller Inventory Grids, User Configuration Patch, Smaller Player Icon (файлы `map_spots*.xml` в ядре без изменений), Improved LuaJIT Library и SweetFX (вне gamedata).

## Аддон и опции

Аддон совместим только с ядром, не с опциями: опции ставятся поверх ядра, аддон поверх всего. Файлы, которые заменяет аддон (оружие и `actor.ltx` для Alternative Ballistics, Restored Pistol Ironsights Aiming, Reasonable Machine Gun Nest Lethality; `character_desc_*` для Reduced Grenade Spam; `system.ltx` для Smaller Crosshair; русский `st_items_weapons.xml` для Real Weapon Names), опция не меняет: эффект пропадает, но ничего не ломается. Это принято, отдельных версий опций под аддон не делаем.

## Поддержка в актуальном состоянии

Опции — полные копии файлов, поэтому любая правка файла ядра, который есть в опции, будет затёрта при её установке. `tools/check_optional.py` помнит, под какую версию файла ядра собрана каждая опция (`tools/optional_manifest.json`), и показывает опции, у которых файл ядра изменился (DRIFT): их надо слить заново (`git merge-file`: база = файл как был, ours = файл ядра сейчас, theirs = файл опции) и принять командой `--update`. Запускать перед сборкой.

## Замечание

Sleeping Bag даёт игроку спальник со сном (`atmsleep.script`); Freeplay имеет свой сон на матрасах (`fp_sleep`). Вместе работают, но дублируют друг друга.
