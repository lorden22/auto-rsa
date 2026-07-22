# Bryan Lorden
# Moomoo API (official moomoo OpenAPI via the OpenD gateway)

import contextlib
import os
import socket
import traceback
from asyncio import AbstractEventLoop
from time import sleep
from typing import cast

from dotenv import load_dotenv
from moomoo import RET_OK, Currency, OpenSecTradeContext, OrderType, SecurityFirm, TrdEnv, TrdMarket, TrdSide

from src.helper_api import Brokerage, StockOrder, mask_string, print_all_holdings, print_and_discord

DEFAULT_OPEND_HOST = "127.0.0.1"
DEFAULT_OPEND_PORT = 11111
OPEND_CONNECT_TIMEOUT = 5


def check_opend_reachable(host: str, port: int) -> None:
    """Fail fast if the OpenD gateway isn't reachable.

    The SDK's context constructor retries an unreachable gateway forever
    instead of raising, which would hang the whole bot run.
    """
    try:
        socket.create_connection((host, port), timeout=OPEND_CONNECT_TIMEOUT).close()
    except OSError as e:
        msg = f"OpenD gateway not reachable at {host}:{port}: {e}"
        raise Exception(msg) from e


def moomoo_init() -> Brokerage | None:
    """Initialize Moomoo trade contexts through the OpenD gateway.

    Each credential set is HOST:PORT:TRADING_PIN pointing at a running
    OpenD gateway instance (one OpenD login per moomoo account).
    """
    # Initialize .env file
    load_dotenv()
    # Import Moomoo account
    if not os.getenv("MOOMOO"):
        print("Moomoo not found, skipping...")
        return None
    moomoo_obj = Brokerage("Moomoo")
    print("Logging in to Moomoo...")
    # Contexts hold live OpenD connections until explicitly closed, so track
    # them to clean up on failure
    contexts: list[OpenSecTradeContext] = []
    for index, account in enumerate(os.environ["MOOMOO"].strip().split(","), start=1):
        name = f"Moomoo {index}"
        creds = account.strip().split(":")
        host = creds[0] or DEFAULT_OPEND_HOST
        port = int(creds[1]) if len(creds) > 1 and creds[1] else DEFAULT_OPEND_PORT
        trading_pin = creds[2] if len(creds) > 2 else ""  # noqa: PLR2004
        try:
            check_opend_reachable(host, port)
            trd_ctx = OpenSecTradeContext(filter_trdmarket=TrdMarket.US, host=host, port=port, security_firm=SecurityFirm.FUTUINC)
            contexts.append(trd_ctx)
            ret, acc_list = trd_ctx.get_acc_list()
            if ret != RET_OK:
                msg = f"Error getting account list from OpenD: {acc_list}"
                raise Exception(msg)
            # Unlock trading with the 6-digit trading PIN (required for real orders)
            if trading_pin:
                ret, unlock_result = trd_ctx.unlock_trade(password=trading_pin)
                if ret != RET_OK:
                    msg = f"Error unlocking trade: {unlock_result}"
                    raise Exception(msg)
            real_accounts = acc_list[acc_list["trd_env"] == TrdEnv.REAL]
            if real_accounts.empty:
                msg = "No real Moomoo accounts found on this OpenD login"
                raise Exception(msg)
            for acc_id in real_accounts["acc_id"]:
                account_number = str(acc_id)
                print(mask_string(account_number))
                moomoo_obj.set_account_number(name, account_number)
                ret, acc_info = trd_ctx.accinfo_query(trd_env=TrdEnv.REAL, acc_id=int(acc_id), currency=Currency.USD)
                moomoo_obj.set_account_totals(name, account_number, float(acc_info["total_assets"].iloc[0]) if ret == RET_OK else 0)
            moomoo_obj.set_logged_in_object(name, trd_ctx)
        except Exception as e:
            print(f"Error logging in to Moomoo: {e}")
            print(traceback.format_exc())
            for ctx in contexts:
                with contextlib.suppress(Exception):
                    ctx.close()
            return None
    print("Logged in to Moomoo!")
    return moomoo_obj


def moomoo_cleanup(moomoo_o: Brokerage) -> None:
    """Close all OpenD trade contexts.

    The SDK keeps connections, keep-alive traffic, and reconnect threads
    alive until an explicit close, so this must run after every command.
    """
    for key in moomoo_o.get_account_numbers():
        with contextlib.suppress(Exception):
            cast("OpenSecTradeContext", moomoo_o.get_logged_in_objects(key)).close()


def moomoo_holdings(moomoo_o: Brokerage, loop: AbstractEventLoop | None = None) -> None:
    """Retrieve and display all Moomoo account holdings."""
    for key in moomoo_o.get_account_numbers():
        trd_ctx = cast("OpenSecTradeContext", moomoo_o.get_logged_in_objects(key))
        for account in moomoo_o.get_account_numbers(key):
            try:
                ret, positions = trd_ctx.position_list_query(trd_env=TrdEnv.REAL, acc_id=int(account), currency=Currency.USD)
                if ret != RET_OK:
                    msg = f"Error getting positions: {positions}"
                    raise Exception(msg)
                for _, row in positions.iterrows():
                    # Codes are prefixed with the market, like "US.AAPL"
                    symbol = str(row["code"]).split(".", 1)[-1]
                    moomoo_o.set_holdings(key, account, symbol, float(row["qty"]), float(row["nominal_price"]))
            except Exception as e:
                print_and_discord(f"{key} {mask_string(account)}: Error getting holdings: {e}", loop=loop)
                print(traceback.format_exc())
                continue
    print_all_holdings(moomoo_o, loop=loop)


def moomoo_transaction(moomoo_o: Brokerage, order_obj: StockOrder, loop: AbstractEventLoop | None = None) -> None:
    """Handle Moomoo API transactions."""
    print()
    print("==============================")
    print("Moomoo")
    print("==============================")
    print()
    for s in order_obj.get_stocks():
        for key in moomoo_o.get_account_numbers():
            trd_ctx = cast("OpenSecTradeContext", moomoo_o.get_logged_in_objects(key))
            print_and_discord(
                f"{key}: {order_obj.get_action()}ing {order_obj.get_amount()} of {s}",
                loop=loop,
            )
            for account in moomoo_o.get_account_numbers(key):
                print_account = mask_string(account)
                if order_obj.get_dry():
                    print_and_discord(
                        f"{key} {print_account}: Running in DRY mode. Transaction would've been: {order_obj.get_action()} {order_obj.get_amount()} of {s}",
                        loop=loop,
                    )
                    continue
                try:
                    side = TrdSide.BUY if order_obj.get_action() == "buy" else TrdSide.SELL
                    # Price is ignored for market orders but required by the SDK
                    ret, order_data = trd_ctx.place_order(
                        price=0,
                        qty=order_obj.get_amount(),
                        code=f"US.{s}",
                        trd_side=side,
                        order_type=OrderType.MARKET,
                        trd_env=TrdEnv.REAL,
                        acc_id=int(account),
                    )
                    if ret != RET_OK:
                        msg = f"Error placing order: {order_data}"
                        raise Exception(msg)
                    order_status = str(order_data["order_status"].iloc[0])
                    print_and_discord(
                        f"{key} {print_account}: {order_obj.get_action()} {order_obj.get_amount()} of {s}: {order_status}",
                        loop=loop,
                    )
                except Exception as e:
                    print_and_discord(
                        f"{key} {print_account}: Error submitting order: {e}",
                        loop=loop,
                    )
                    print(traceback.format_exc())
                    continue
                sleep(1)
