# Gold tracker

Saudi gold prices, charted, from https://saudigoldprice.com/. `update.py` runs every hour through GitHub Actions and saves the prices in `live.json`.

`prices.csv` holds older daily and monthly prices. Purchases are never stored here: the app keeps them only on the phone that entered them.
