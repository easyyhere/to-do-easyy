import os
import logging
import requests
import threading
from flask import Flask
from datetime import datetime, timedelta

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes
)

# --- 1. SERWER DLA UPTIMEROBOT ---
app_web = Flask(__name__)


@app_web.route('/')
def home():
    return "Bot Pokémon GO żyje, działa i ma się świetnie! 🟢"


def run_web():
    port = int(os.environ.get("PORT", 8080))
    import logging as flask_logging
    flask_logging.getLogger('werkzeug').setLevel(flask_logging.ERROR)
    app_web.run(host="0.0.0.0", port=port)


# ---------------------------------

# Logging bota
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("Brak BOT_TOKEN! Sprawdź zmienne środowiskowe na Renderze.")


# --- 2. LOGIKA BOTA TELEGRAM ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Wyświetla menu główne z wydarzeniami na ten tydzień"""
    keyboard = [
        [InlineKeyboardButton("⚔️ Raidy", callback_data="raids")],
        [InlineKeyboardButton("🌀 Max", callback_data="max")],
        [InlineKeyboardButton("🎉 Special Events", callback_data="events")],
        [InlineKeyboardButton("🥚 Jajka", callback_data="eggs")],
    ]
    tekst_powitalny = (
        "📅 <b>Wydarzenia na ten tydzień w Pokémon GO!</b>\n\n"
        "Wybierz interesującą Cię kategorię z menu poniżej.\n\n"
        "🔍 <b>Nowość:</b> Wpisz <code>/szukaj nazwa_pokemona</code> (np. /szukaj charizard), aby sprawdzić jego słabości w Pokédexie!"
    )
    await update.message.reply_text(
        tekst_powitalny,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="HTML"
    )


async def szukaj_pokemon(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Wyszukuje Pokémona w PokéAPI po wpisaniu /szukaj nazwa"""
    if not context.args:
        await update.message.reply_text(
            "❌ Podaj nazwę Pokémona!\n\n"
            "👉 <b>Przykład:</b> <code>/szukaj lucario</code>",
            parse_mode="HTML"
        )
        return

    pokemon_name = context.args[0].lower()
    wiadomosc_ladowania = await update.message.reply_text(
        f"⏳ Otwieram Pokédex dla: <b>{pokemon_name.capitalize()}</b>...", parse_mode="HTML")

    try:
        # Pobieramy dane z PokéAPI
        url = f"https://pokeapi.co/api/v2/pokemon/{pokemon_name}"
        response = requests.get(url)

        if response.status_code == 404:
            await wiadomosc_ladowania.edit_text("❌ Nie znalazłem takiego Pokémona. Sprawdź, czy nie ma literówki!")
            return

        dane = response.json()

        nazwa = dane['name'].capitalize()
        waga = dane['weight'] / 10
        wzrost = dane['height'] / 10
        zdjecie_url = dane['sprites']['other']['official-artwork']['front_default']

        typy = [t['type']['name'] for t in dane['types']]
        typy_str = ", ".join(typy).title()

        # Szukamy słabości (od czego dostaje x2 obrażeń)
        slabosci = set()
        for t in dane['types']:
            type_url = t['type']['url']
            type_res = requests.get(type_url).json()
            for weak in type_res['damage_relations']['double_damage_from']:
                slabosci.add(weak['name'].title())

        slabosci_str = ", ".join(slabosci) if slabosci else "Brak wyraźnych słabości"

        tekst = f"📖 <b>Pokédex: {nazwa}</b>\n\n"
        tekst += f"🏷 <b>Typ:</b> {typy_str}\n"
        tekst += f"⚖️ <b>Waga:</b> {waga} kg | 📏 <b>Wzrost:</b> {wzrost} m\n\n"
        tekst += f"⚔️ <b>Słabości (Bij go tymi typami!):</b>\n🔸 {slabosci_str}"

        # Wysyłamy zdjęcie i tekst
        await wiadomosc_ladowania.delete()
        await update.message.reply_photo(
            photo=zdjecie_url,
            caption=tekst,
            parse_mode="HTML"
        )

    except Exception as e:
        await wiadomosc_ladowania.edit_text(f"❌ Wystąpił błąd sieci: {e}")


async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Obsługuje kliknięcia w menu"""
    query = update.callback_query
    await query.answer()

    przycisk_powrotu = [[InlineKeyboardButton("« Powrót do menu", callback_data="main_menu")]]

    if query.data == "main_menu":
        keyboard = [
            [InlineKeyboardButton("⚔️ Raidy", callback_data="raids")],
            [InlineKeyboardButton("🌀 Max", callback_data="max")],
            [InlineKeyboardButton("🎉 Special Events", callback_data="events")],
            [InlineKeyboardButton("🥚 Jajka", callback_data="eggs")],
        ]
        tekst_powitalny = (
            "📅 <b>Wydarzenia na ten tydzień w Pokémon GO!</b>\n\n"
            "Wybierz interesującą Cię kategorię z menu poniżej.\n\n"
            "🔍 <b>Nowość:</b> Wpisz <code>/szukaj nazwa_pokemona</code> (np. /szukaj charizard), aby sprawdzić jego słabości w Pokédexie!"
        )
        await query.edit_message_text(
            tekst_powitalny,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="HTML"
        )
    elif query.data == "raids":
        await query.edit_message_text("⏳ Pobieranie kalendarza raidów...", parse_mode="HTML")
        try:
            # Zmieniamy źródło na events.json, które ma dokładne daty!
            api_url = "https://raw.githubusercontent.com/bigfoott/ScrapedDuck/data/events.json"
            response = requests.get(api_url)
            dane = response.json()

            tekst_raidow = "⚔️ <b>Raidy w tym tygodniu:</b>\n\n"
            znaleziono_raidy = False

            dzisiaj = datetime.now().date()
            za_tydzien = dzisiaj + timedelta(days=7)

            for event in dane:
                nazwa = event.get("name", event.get("heading", "Nieznany boss"))
                kategoria = str(event.get("eventType", "")).lower()

                # Szukamy tylko wydarzeń rajdowych (np. raid-battles, raid-hour)
                if "raid" in kategoria:
                    start_str = str(event.get("start", "Brak"))[:10]
                    koniec_str = str(event.get("end", "Brak"))[:10]

                    try:
                        start_data = datetime.strptime(start_str, "%Y-%m-%d").date()
                        koniec_data = datetime.strptime(koniec_str, "%Y-%m-%d").date()

                        # Magiczny filtr: czy raid jest aktywny dzisiaj lub zaczyna się w ciągu 7 dni?
                        if koniec_data >= dzisiaj and start_data <= za_tydzien:

                            # Czyszczenie nazwy, żeby wyglądało to jak w profesjonalnym bocie
                            czysta_nazwa = nazwa.replace(" in 5-star Raid Battles", " (5-Star)")
                            czysta_nazwa = czysta_nazwa.replace(" in Mega Raids", " (Mega)")
                            czysta_nazwa = czysta_nazwa.replace(" in Shadow Raids", " (Shadow)")

                            # Dynamiczny status - zielona kropka jeśli można bić już dziś
                            if start_data <= dzisiaj <= koniec_data:
                                status = "🟢 Aktywne teraz!"
                            else:
                                status = "⏳ Nadchodzące"

                            tekst_raidow += f"🔸 <b>{czysta_nazwa}</b>\n📅 {start_str} ➡️ {koniec_str}\n{status}\n\n"
                            znaleziono_raidy = True

                    except ValueError:
                        pass

            if not znaleziono_raidy:
                tekst_raidow += "<i>Brak informacji o raidach na ten tydzień.</i>"

            await query.edit_message_text(tekst_raidow, reply_markup=InlineKeyboardMarkup(przycisk_powrotu),
                                          parse_mode="HTML")
        except Exception as e:
            await query.edit_message_text(f"❌ Wystąpił błąd: {e}", reply_markup=InlineKeyboardMarkup(przycisk_powrotu))

    elif query.data == "max":
        await query.edit_message_text("⏳ Sprawdzam kalendarz bitew Max...", parse_mode="HTML")
        try:
            api_url = "https://raw.githubusercontent.com/bigfoott/ScrapedDuck/data/events.json"
            response = requests.get(api_url)
            dane = response.json()

            tekst_max = "🌀 <b>Bitwy Max w tym tygodniu:</b>\n\n"
            znaleziono_max = False

            dzisiaj = datetime.now().date()
            za_tydzien = dzisiaj + timedelta(days=7)

            for event in dane:
                nazwa = event.get("name", event.get("heading", "Nieznana nazwa"))
                kategoria = str(event.get("eventType", ""))

                if "max" in nazwa.lower() or "max" in kategoria.lower():
                    start_str = str(event.get("start", "Brak"))[:10]
                    koniec_str = str(event.get("end", "Brak"))[:10]

                    try:
                        start_data = datetime.strptime(start_str, "%Y-%m-%d").date()
                        koniec_data = datetime.strptime(koniec_str, "%Y-%m-%d").date()

                        if koniec_data >= dzisiaj and start_data <= za_tydzien:
                            nazwa = nazwa.replace(" during Max Monday", "")
                            tekst_max += f"🔸 <b>{nazwa}</b>\n📅 {start_str} ➡️ {koniec_str}\n\n"
                            znaleziono_max = True

                    except ValueError:
                        pass

            if not znaleziono_max:
                tekst_max += "<i>Brak bitew Max zaplanowanych na najbliższe 7 dni.</i>"

            await query.edit_message_text(tekst_max, reply_markup=InlineKeyboardMarkup(przycisk_powrotu),
                                          parse_mode="HTML")
        except Exception as e:
            await query.edit_message_text(f"❌ Wystąpił błąd: {e}", reply_markup=InlineKeyboardMarkup(przycisk_powrotu))

    elif query.data == "events":
        await query.edit_message_text("⏳ Przeglądam kalendarz wydarzeń...", parse_mode="HTML")
        try:
            api_url = "https://raw.githubusercontent.com/bigfoott/ScrapedDuck/data/events.json"
            response = requests.get(api_url)
            dane = response.json()

            tekst_events = "🎉 <b>Wydarzenia w tym tygodniu:</b>\n\n"
            znaleziono_events = False

            dzisiaj = datetime.now().date()
            za_tydzien = dzisiaj + timedelta(days=7)

            for event in dane:
                nazwa = event.get("name", event.get("heading", "Nieznane wydarzenie"))
                kategoria = str(event.get("eventType", "")).lower()

                wykluczone_kategorie = ["max-battles", "max-mondays", "season", "pokestop-showcase", "raid-battles"]

                if kategoria not in wykluczone_kategorie and "max" not in nazwa.lower():
                    start_str = str(event.get("start", "Brak"))[:10]
                    koniec_str = str(event.get("end", "Brak"))[:10]

                    try:
                        start_data = datetime.strptime(start_str, "%Y-%m-%d").date()
                        koniec_data = datetime.strptime(koniec_str, "%Y-%m-%d").date()

                        if koniec_data >= dzisiaj and start_data <= za_tydzien:
                            tekst_events += f"🔸 <b>{nazwa}</b>\n📅 {start_str} ➡️ {koniec_str}\n\n"
                            znaleziono_events = True

                    except ValueError:
                        pass

            if not znaleziono_events:
                tekst_events += "<i>Brak specjalnych wydarzeń w najbliższych dniach.</i>"

            await query.edit_message_text(tekst_events, reply_markup=InlineKeyboardMarkup(przycisk_powrotu),
                                          parse_mode="HTML")
        except Exception as e:
            await query.edit_message_text(f"❌ Wystąpił błąd: {e}", reply_markup=InlineKeyboardMarkup(przycisk_powrotu))

    elif query.data == "eggs":
        await query.edit_message_text("⏳ Otwieram inkubatory...", parse_mode="HTML")
        try:
            api_url = "https://raw.githubusercontent.com/bigfoott/ScrapedDuck/data/eggs.json"
            response = requests.get(api_url)

            if response.status_code != 200:
                await query.edit_message_text("❌ Wygląda na to, że plik 'eggs.json' nie istnieje na serwerze API.",
                                              reply_markup=InlineKeyboardMarkup(przycisk_powrotu))
                return

            dane = response.json()
            jajka_grupy = {}

            for jajko in dane:
                nazwa = jajko.get("name", "Nieznany")
                dystans = str(jajko.get("eggType", "Inne"))
                shiny = jajko.get("canBeShiny", False)

                if shiny:
                    nazwa += " ✨"

                if dystans not in jajka_grupy:
                    jajka_grupy[dystans] = []

                jajka_grupy[dystans].append(nazwa)

            tekst_eggs = "🥚 <b>Aktualne Jajka w Pokémon GO:</b>\n"
            tekst_eggs += "<i>(✨ = może być shiny)</i>\n\n"

            kolejnosc = ["2 km", "5 km", "7 km", "10 km", "12 km"]

            for dystans in kolejnosc:
                if dystans in jajka_grupy and jajka_grupy[dystans]:
                    tekst_eggs += f"🟩 <b>Jajka {dystans}:</b>\n"
                    tekst_eggs += ", ".join(jajka_grupy[dystans]) + "\n\n"

            for dystans, pokemony in jajka_grupy.items():
                if dystans not in kolejnosc and pokemony:
                    tekst_eggs += f"🟪 <b>Jajka {dystans}:</b>\n"
                    tekst_eggs += ", ".join(pokemony) + "\n\n"

            await query.edit_message_text(tekst_eggs, reply_markup=InlineKeyboardMarkup(przycisk_powrotu),
                                          parse_mode="HTML")

        except Exception as e:
            await query.edit_message_text(f"❌ Wystąpił błąd: {e}", reply_markup=InlineKeyboardMarkup(przycisk_powrotu))


def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("szukaj", szukaj_pokemon))
    app.add_handler(CallbackQueryHandler(menu_handler))

    threading.Thread(target=run_web, daemon=True).start()

    print("🤖 Bot wystartował!")
    app.run_polling(drop_pending_updates=True)


if __name__ == '__main__':
    main()