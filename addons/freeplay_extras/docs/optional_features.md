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

## Перекрываются аддоном (опция тихо не действует)

Аддон ставится последним и заменяет файлы целиком. Крэша нет, но эффект опции в этих файлах пропадает:

- Alternative Ballistics: 65 файлов (оружие, апгрейды, `actor.ltx`, `ui_icon_equipment.dds`) — оружие и параметры из аддона.
- Restored Pistol Ironsights Aiming: 10 файлов оружия. Reasonable Machine Gun Nest Lethality: `w_mounted.ltx`.
- Real Weapon Names: `text/rus/st_items_weapons.xml` (в остальных языках работает).
- Reduced Grenade Spam: `character_desc_{darkvalley,escape,agroprom,military,garbage}.xml`.
- Smaller Crosshair: `configs/system.ltx` (в аддоне system.ltx с include'ами Freeplay).

Слияние правок опции в файлы аддона технически возможно (Reduced Grenade Spam сливается чисто; оружие даёт конфликты), но класть слитый файл в папку опции нельзя: он ссылается на предметы аддона, а опция может ставиться без него. Решение, если нужно: «Optional» внутри самого аддона (отдельные папки совместимости). Ждёт решения.

## Замечание

Sleeping Bag даёт игроку спальник со сном (`atmsleep.script`); Freeplay имеет свой сон на матрасах (`fp_sleep`). Вместе работают, но дублируют друг друга.
