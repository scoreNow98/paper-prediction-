# Labelling question types

Each paper's `data/ME/types/<paper>/sheet.csv` lists its questions with page and topic. The topic is settled; don't change it. Choose the question's type from `data/ME/types.json`.

1. Only choose a type whose id starts with the sheet's topic (`mach.cutting` -> `mach.cutting.life`). If none fits, write `none`. Topics without types always get `none`.
2. Judge by what the solver must find or do, not by the story or the wording. Solve the question far enough to be sure.
3. If two types fit, take the one for the quantity finally asked. If that doesn't settle it, take the one that takes most of the work.
4. A type that asks for a value beats a "concept", "match" or "classify" type whenever numbers must be calculated. A statement question goes to the type its statements are about, if they are all about one.
5. Use `none` only when no definition covers the question, not when two do.
6. A match question whose items cover several types: take the type most items belong to; on a tie, the first item's type.
