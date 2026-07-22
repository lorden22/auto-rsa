# Account Limits Per Brokerage

How many accounts you can realistically run with this bot, per broker. Last reviewed: **July 2026**.

There are two separate limits that matter:

1. **The bot's limit** — effectively none. Every broker `.env` variable accepts multiple comma-separated logins (`BROKER="user1:pass1,user2:pass2"`), and when one login has multiple accounts under it (e.g. Schwab, Tradier, moomoo), the bot automatically finds and uses all of them.
2. **The brokerage's limit** — how many accounts one person can actually open. This is the real constraint, and it's documented below.

> ⚠️ **Disclaimers:** Broker policies change frequently and without notice. "Rounds up" behavior in reverse splits is decided per-split by the broker/transfer agent and is never guaranteed. Several brokers have closed accounts of users who repeatedly harvest round-ups (see [Ban risk](#ban-risk) below). Nothing here is financial advice — verify against the broker's current terms before opening accounts.

## Summary Table

| Broker | Max accounts per person | Multiple logins? | Rounds up in reverse splits? | Notes |
| --- | --- | --- | --- | --- |
| BBAE | 1 | — | Yes (community) | Sister app of dSPAC (both Redbridge Securities); 1 account per app |
| Chase (JPM Self-Directed) | Multiple (individual, joint, IRAs; no published cap) | ✅ | Yes (community) | Multi-account under one login supported |
| dSPAC | 1 | — | Yes (community) | Sister app of BBAE; 1 account per app |
| Fennel | Multiple — **email Fennel support to open more** | ✅ | Yes (community) | $5/month subscription **per account**; official: [Fennel help](https://help.fennel.com/article/150-account-limitations) |
| Fidelity | Effectively unlimited brokerage accounts under one login | ✅ | Yes — historically one of the most reliable | Multiple accounts under one login are all used by the bot |
| Firstrade | Multiple (individual, joint, IRAs; no published cap) | ✅ | Yes (community) | |
| moomoo | 1 login; up to 2 trading accounts (cash + margin) under it | ✅ (one OpenD instance per login) | Yes — "rounds up consistently" (community, 2025) | Individual accounts only, no joint/IRA ([moomoo US](https://www.moomoo.com/us/support/topic4_275)); each login needs its own OpenD gateway instance |
| Plynk | 1 brokerage account | ✅ (multiple household members) | Yes (community) | 1 account per person; $2/month fee applies below certain balances |
| Public | **5 brokerage accounts per login** (1 margin max, rest cash) + Trad IRA + Roth IRA | ✅ | Yes (community) | Official: [Public help](https://help.public.com/en/articles/9307219-can-i-have-more-than-one-account-at-public); absorbed Tornado's retail accounts Sep 2025 |
| Robinhood | 1 individual + 1 joint + Trad IRA + Roth IRA | ✅ | Sometimes — official policy is cash-in-lieu, but issuer-mandated round-ups pass through | [RH fractional policy](https://robinhood.com/us/en/support/articles/fractional-shares/) |
| Schwab | Multiple (individual, joint, IRAs, custodial; no published cap) | ✅ | Yes / varies per split | Use `SCHWAB_ACCOUNT_NUMBERS` to target specific accounts; thinkorswim must be enabled on all |
| SoFi | 1 active invest + joint + Trad/Roth/SEP IRA | ✅ | Yes (community) | [SoFi account types](https://support.sofi.com/hc/en-us/articles/360040123311) |
| Tastytrade | Multiple (individual, joint, IRAs; no published cap) | ✅ | Sometimes — has deposited unsellable fractional shares instead | |
| Tornado | ☠️ Dead — retail accounts moved to Public (Sep 2025) | — | — | [Public × Tornado](https://www.prnewswire.com/news-releases/public-acquires-tornados-investing-accounts-302549250.html); kept in the bot for legacy reasons only |
| Tradier | Multiple accounts under one login (no published cap) | ✅ | Yes, **with fees** (~$0.35/trade + ~$0.75 per reverse split) | Bot auto-detects all accounts on the access token |
| Vanguard | Multiple (individual, joint, IRAs; no published cap) | ✅ | Historically pays cash-in-lieu on many splits | Slowest broker in the bot (excluded from `most`) |
| Webull | 2 individual (1 cash + 1 margin — **must be separate logins**) + 1 IRA | ✅ | Yes (community) | Official: [Webull FAQ](https://www.webull.com/help/faq/460-Can-I-have-multiple-concurrent-Webull-trading-accounts) |
| Wells Fargo (WellsTrade) | Multiple (individual, joint, IRAs; no published cap) | ✅ | Yes (community) | Selenium-based; slower and more fragile |

## How to scale account count

Rough practical ceiling per person, using only brokers this bot supports (excluding joint accounts, IRAs, and household members):

- **Fixed-limit brokers:** Public (5) + Webull (2) + Robinhood (1) + SoFi (1) + moomoo (1-2) + Plynk (1) + BBAE (1) + dSPAC (1) ≈ **13-14 accounts**
- **No-published-cap brokers:** Fidelity, Schwab, Chase, Firstrade, Tastytrade, Tradier, Vanguard, Wells Fargo — practical limits are set by how many accounts each broker's compliance team tolerates, commonly **2-5 each** before questions get asked
- **Fennel:** pay-per-account ($5/month each) — economical only if your per-split profit clears the subscription
- Community reports of large-scale RSA setups commonly cite **20-50 accounts** total across brokers; each additional account adds login/2FA maintenance and ban risk

Adding joint accounts, IRAs (where the broker processes round-ups in them), and additional household members can roughly double these numbers, at the cost of more complex tax reporting.

## Ban risk

Reverse-split round-up harvesting is monitored by brokers, and the risk is real:

- **Ally Invest** terminated a well-known RSA blogger's account for "trading activity [that] is not a good fit" (and charges ~$4.95 per reverse split) — which is why it isn't supported here.
- Community reports describe brokers flagging "abuse of corporate actions"; some brokers share data about suspicious traders.
- **SIFMA** (the securities industry association) formally asked NYSE/Nasdaq in March 2025 to make **cash-in-lieu the default** for fractional shares in reverse splits, citing round-up abuse ([SIFMA letter](https://www.sifma.org/advocacy/letters/reverse-stock-splits-and-fractional-share-round-ups)). If exchanges adopt this, round-up opportunities shrink across all brokers.

Practical guidance: keep balances above dust levels, don't run every split through every account every time, and treat any single broker as disposable.

## Brokers researched and rejected

| Broker | Why not |
| --- | --- |
| Merrill Edge | Rounds up (as of late 2024), but no usable API/library exists (Bank of America login stack) |
| E*TRADE (Morgan Stanley) | Pays cash-in-lieu; API tokens also expire nightly requiring manual re-auth |
| Interactive Brokers | Pays cash-in-lieu for fractional shares |
| Alpaca | Explicitly always deposits fractional shares (no round-up) |
| TradeStation | Round-up status unconfirmed; API access requires manual approval and reportedly ~$10k minimum |
| Ally Invest | Charges ~$4.95/reverse split and has banned RSA users |
| M1 Finance | Liquidates fractionals to cash; batch trading windows can't do on-demand orders |
| eToro USA | Official API launched Oct 2025 but still waitlist-gated, no Python trading SDK yet |
| Stash / Cash App / Acorns / Betterment | Fractional-native or robo platforms; no round-ups, no usable APIs |
