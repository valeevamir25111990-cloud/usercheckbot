from telethon import TelegramClient, errors, functions

async def check_exact(client, username):
    try:
        result = await client(functions.account.CheckUsernameRequest(username=username))
        return "free" if result else "taken"
    except errors.UsernameInvalidError:
        return "invalid"
    except errors.UsernameOccupiedError:
        return "taken"
    except errors.UsernamePurchaseAvailableError:
        return "fragment"
