# Data

The event log is BPI Challenge 2019 by Boudewijn van Dongen, published on 4TU.ResearchData under CC BY 4.0:
https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1

It is not stored in this repository. Download the compressed version (17 MB) from the challenge organizers:

```bash
curl -fL --create-dirs -o data/raw/BPI_Challenge_2019.xes.gz \
  https://icpmconference.org/2019/wp-content/uploads/sites/6/2019/01/log_IEEE.xes_.gz
```

The unpacked file is 728,558,522 bytes and identical to the one on 4TU (MD5 `4eb909242351193a61e1c15b9c3cc814`).

`python3 src/xes_to_csv.py` converts it into two tables in `data/interim`: `cases.csv` (251,734 order items) and
`events.csv` (1,595,923 events).
