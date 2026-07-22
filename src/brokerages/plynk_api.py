# Bryan Lorden
# Plynk API

import asyncio
import os
import traceback
from time import sleep
from typing import cast

from discord.ext.commands import Bot
from dotenv import load_dotenv
from plynk_api import Plynk

from src.helper_api import Brokerage, StockOrder, get_otp_from_discord, mask_string, print_all_holdings, print_and_discord

SUB_DOLLAR_PRICE = 1.00


def plynk_init(bot_obj: Bot | None = None, loop: asyncio.AbstractEventLoop | None = None) -> Brokerage | None:
    """Initialize Plynk API."""
    # Initialize .env file
    load_dotenv()
    if not os.getenv("PLYNK"):
        print("Plynk not found, skipping...")
        return None
    accounts = os.environ["PLYNK"].strip().split(",")
    plynk_obj = Brokerage("Plynk")
    print("Logging in to Plynk...")
    for index, account in enumerate(accounts, start=1):
        name = f"Plynk {index}"
        try:
            account_creds = account.split(":")
            plynk = Plynk(
                username=account_creds[0],
                password=account_creds[1],
                filename=f"plynk{index}.pkl",
                path="./creds/",
            )
            otp_callback = None
            if bot_obj is not None and loop is not None:

                def otp_callback(bot_obj: Bot = bot_obj, loop: asyncio.AbstractEventLoop = loop, name: str = name) -> str:
                    """Fetch the SMS OTP code from Discord."""
                    sms_code = asyncio.run_coroutine_threadsafe(
                        get_otp_from_discord(bot_obj, name, timeout=300, loop=loop),
                        loop,
                    ).result()
                    if sms_code is None:
                        msg = f"{name} code not received in time..."
                        raise Exception(msg)
                    return sms_code

            # Falls back to console input() for the OTP when not running in Discord
            plynk.login(otp_callback=otp_callback)
            account_number = plynk.get_account_number()
            plynk_obj.set_account_number(name, account_number)
            plynk_obj.set_account_totals(name, account_number, plynk.get_account_total(account_number))
            plynk_obj.set_logged_in_object(name, plynk)
            print(f"The following Plynk account was found: {mask_string(account_number)}")
        except Exception as e:
            print(f"Error logging in to Plynk: {e}")
            print(traceback.format_exc())
            return None
    print("Logged in to Plynk!")
    return plynk_obj


def plynk_holdings(plynk_o: Brokerage, loop: asyncio.AbstractEventLoop | None = None) -> None:
    """Retrieve and display all Plynk account holdings."""
    for key in plynk_o.get_account_numbers():
        plynk = cast("Plynk", plynk_o.get_logged_in_objects(key))
        for account in plynk_o.get_account_numbers(key):
            try:
                holdings = plynk.get_account_holdings(account)
                for holding in holdings:
                    symbol = holding.get("security", {}).get("symbol")
                    if symbol is None:
                        continue
                    quantity = float(holding.get("securityCount", 0))
                    value = float(holding.get("currentValue", 0))
                    price = round(value / quantity, 2) if quantity else 0
                    plynk_o.set_holdings(key, account, symbol, quantity, price)
            except Exception as e:
                print_and_discord(f"{key} {mask_string(account)}: Error getting holdings: {e}", loop)
                print(traceback.format_exc())
                continue
    print_all_holdings(plynk_o, loop)


def plynk_transaction(plynk_o: Brokerage, order_obj: StockOrder, loop: asyncio.AbstractEventLoop | None = None) -> None:
    """Handle Plynk API transactions."""
    print()
    print("==============================")
    print("Plynk")
    print("==============================")
    print()
    for s in order_obj.get_stocks():
        for key in plynk_o.get_account_numbers():
            plynk = cast("Plynk", plynk_o.get_logged_in_objects(key))
            print_and_discord(
                f"{key}: {order_obj.get_action()}ing {order_obj.get_amount()} of {s}",
                loop,
            )
            for account in plynk_o.get_account_numbers(key):
                print_account = mask_string(account)
                try:
                    stock_price = plynk.get_stock_price(s)
                    if stock_price >= SUB_DOLLAR_PRICE:
                        order = plynk.place_order_quantity(
                            account_number=account,
                            ticker=s,
                            quantity=order_obj.get_amount(),
                            side=order_obj.get_action(),
                            price="market",
                            dry_run=order_obj.get_dry(),
                        )
                    else:
                        # Plynk only supports dollar-based orders for stocks under $1
                        buffer = 0.01 if order_obj.get_action() == "buy" else 0
                        dollar_amount = round(order_obj.get_amount() * stock_price + buffer, 2)
                        print_and_discord(
                            f"{key} {print_account}: {s} is under $1, using dollar-based order of ${dollar_amount}",
                            loop,
                        )
                        order = plynk.place_order_price(
                            account_number=account,
                            ticker=s,
                            quantity=dollar_amount,
                            side=order_obj.get_action(),
                            price="market",
                            dry_run=order_obj.get_dry(),
                        )
                    if order_obj.get_dry():
                        print_and_discord(
                            f"{key} {print_account}: Running in DRY mode. Transaction would've been: {order_obj.get_action()} {order_obj.get_amount()} of {s}",
                            loop,
                        )
                    else:
                        print_and_discord(
                            f"{key} {print_account}: {order_obj.get_action()} {order_obj.get_amount()} of {s}: Success",
                            loop,
                        )
                        print(f"Order response: {order}")
                except Exception as e:
                    print_and_discord(
                        f"{key} {print_account}: Error submitting order: {e}",
                        loop,
                    )
                    print(traceback.format_exc())
                    continue
                sleep(1)
