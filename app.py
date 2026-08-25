from flask import Flask, render_template, request, session
from wave_calculator import WaveConditions, EXPERIENCE_DEFAULTS
import requests

# this script basically handles everything, it grabs the the current conditions from open meteo, calculates and visualises the waves, handles user preference
#and controls the different webpages

app = Flask(__name__)
app.secret_key = "random-key-replace-later"  # needed for sessions to work


CONVERSIONRATIO = 3.28084 # m to ft and vice versa


# lyall bay coordiantes for open meteo
LYALL_BAY_LAT = -41.3373
LYALL_BAY_LON = 174.8025

OPEN_METEO_MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"


def fetchLiveConditions():
    #grabs the current conditions from open meteo and raises any fails so the user can use manual entry

    params = {
        "latitude": LYALL_BAY_LAT,
        "longitude": LYALL_BAY_LON,
        "current": "swell_wave_height,swell_wave_period,sea_level_height_msl",
        "timezone": "Pacific/Auckland",
    }

    response = requests.get(
        OPEN_METEO_MARINE_URL,
        params=params,
        timeout=5
    )

    response.raise_for_status()

    data = response.json()
    current = data["current"]

    #open meteo returns null if a field has no data for that thing
    if (
        current["swell_wave_height"] is None
        or current["swell_wave_period"] is None
        or current["sea_level_height_msl"] is None
    ):
        raise ValueError("Live data unavailable for this location")

    return {
        "swellHeight": current["swell_wave_height"],
        "swellPeriod": current["swell_wave_period"],
        "tideHeight": current["sea_level_height_msl"],
    }


def buildResult(wave, unit):
    # Builds the result dict from a WaveConditions object,
    # converting to the display unit.

    breakingHeight = wave.breakingHeight()

    displayHeight = (
        breakingHeight
        if unit == "metric"
        else breakingHeight * CONVERSIONRATIO
    )

    return {
        "breakingHeight": round(displayHeight, 2),
        "unitLabel": "m" if unit == "metric" else "ft",
        "breakerType": wave.breakerType(),
        "setInterval": round(wave.setInterval(), 1),
        "heightRatio": round(wave.heightRatio(), 2),
        "waveSpeed": round(wave.waveSpeed(), 2),

        # Unconverted metres.
        # Needed for preference comparisons.
        "breakingHeightRaw": round(breakingHeight, 4),
    }


def parseOptionalFloat(rawValue):
    #takes the calculations from waveconditions and puts it into a dictionary for the webpages to use

    if rawValue is None or rawValue.strip() == "":
        return None

    return float(rawValue)


def resolveHeightAndPeriodRange(
    experienceLevel,
    minHeight,
    maxHeight,
    minPeriod,
    maxPeriod
):
    
    #this fills in any unfilled fields with the default field for the selected experience level
    defaults = EXPERIENCE_DEFAULTS[experienceLevel]

    return {
        "minHeight": (
            minHeight
            if minHeight is not None
            else defaults["minHeight"]
        ),

        "maxHeight": (
            maxHeight
            if maxHeight is not None
            else defaults["maxHeight"]
        ),

        "minPeriod": (
            minPeriod
            if minPeriod is not None
            else defaults["minPeriod"]
        ),

        "maxPeriod": (
            maxPeriod
            if maxPeriod is not None
            else defaults["maxPeriod"]
        ),
    }

#for the homepage/index
@app.route("/")
def home():

    lastConditions = None
    liveDataError = None
    notification = None

    try:
        #grabs live conditions
        live = fetchLiveConditions()

        #calculates current conditions
        wave = WaveConditions(
            live["swellHeight"],
            live["swellPeriod"],
            live["tideHeight"]
        )

        #saves lastest conditions incase API doesn't work or user disconnects from internet
        lastConditions = buildResult(wave, "metric")

        session["lastConditions"] = lastConditions

        prefs = session.get("preferences")

        if prefs and prefs["notifEnabled"]:

            heightOk = (
                lastConditions["breakingHeightRaw"]
                >= prefs["minHeight"]
            )

            if prefs["maxHeight"] is not None:
                heightOk = (
                    heightOk
                    and lastConditions["breakingHeightRaw"]
                    <= prefs["maxHeight"]
                )

            periodOk = (
                live["swellPeriod"]
                >= prefs["minPeriod"]
            )

            if prefs["maxPeriod"] is not None:
                periodOk = (
                    periodOk
                    and live["swellPeriod"]
                    <= prefs["maxPeriod"]
                )

            if heightOk and periodOk:

                #makes it so that when the user reopens or refreshes the page and if they've already recieved a notif before
                #makes it so that it doesn't pop up again

                matchSignature = (
                    lastConditions["breakingHeight"],
                    round(live["swellPeriod"], 1),
                    lastConditions["breakerType"],
                )

                #creates notif
                if session.get("lastNotifiedMatch") != matchSignature:

                    notification = (
                        f"These conditions match your "
                        f"preferences - "
                        f"{lastConditions['breakingHeight']}"
                        f"{lastConditions['unitLabel']} face, "
                        f"{round(live['swellPeriod'], 1)}s period, "
                        f"{lastConditions['breakerType']} wave."
                    )

                    session["lastNotifiedMatch"] = matchSignature

            else:

                #notifies user that condition matches their preference

                session.pop("lastNotifiedMatch", None)

    except (
        requests.RequestException,
        ValueError,
        KeyError
    ):

        #when it cant grab current conditions, it tells user and uses last conditions

        liveDataError = "Live conditions aren't available right now, last known data is being shown. Try refresh."

        lastConditions = session.get("lastConditions")

    #sends to index.html
    return render_template(
        "index.html",
        lastConditions=lastConditions,
        liveDataError=liveDataError,
        notification=notification,
    )


@app.route("/conditions", methods=["GET", "POST"])
def conditions():
#this is for the conditions page
    result = None
    error = None
    submitted = None
    notification = None
    liveDataError = None
    isLive = False

    if request.method == "POST":

        #keeps a copy of what the user inputted so it can be shown again

        submitted = {
            "unit": request.form.get("unit", "metric"),
            "swellHeight": request.form.get("swellHeight", ""),
            "swellPeriod": request.form.get("swellPeriod", ""),
            "tideHeight": request.form.get("tideHeight", ""),
        }

        try:

            unit = submitted["unit"]

            swellHeight = float(
                submitted["swellHeight"]
            )

            swellPeriod = float(
                submitted["swellPeriod"]
            )

            tideHeight = float(
                submitted["tideHeight"] or 0.0
            )

            if unit not in ("metric", "imperial"):
                raise ValueError("Invalid unit selected")

            #conversion stuff going from metric/imperial to other

            swellHeightM = (
                swellHeight
                if unit == "metric"
                else swellHeight / CONVERSIONRATIO
            )

            tideHeightM = (
                tideHeight
                if unit == "metric"
                else tideHeight / CONVERSIONRATIO
            )

            wave = WaveConditions(
                swellHeightM,
                swellPeriod,
                tideHeightM
            )

            result = buildResult(wave, unit)

            #remembers result for homepage

            session["lastConditions"] = result

            #compares the conditions to user preference

            prefs = session.get("preferences")

            if prefs and prefs["notifEnabled"]:

                heightOk = (
                    result["breakingHeightRaw"]
                    >= prefs["minHeight"]
                )

                if prefs["maxHeight"] is not None:
                    heightOk = (
                        heightOk
                        and result["breakingHeightRaw"]
                        <= prefs["maxHeight"]
                    )

                periodOk = (
                    swellPeriod
                    >= prefs["minPeriod"]
                )

                if prefs["maxPeriod"] is not None:
                    periodOk = (
                        periodOk
                        and swellPeriod
                        <= prefs["maxPeriod"]
                    )

                if heightOk and periodOk:

                    notification = (
                        f"These conditions match your "
                        f"preferences - "
                        f"{result['breakingHeight']}"
                        f"{result['unitLabel']} face, "
                        f"{swellPeriod}s period, "
                        f"{wave.breakerType()} wave."
                    )

        except ValueError as e:

            error = str(e)

    else:

        #fill form with lyall bay live conditions from open meteo

        try:

            live = fetchLiveConditions()

            submitted = {
                "unit": "metric",
                "swellHeight": round(
                    live["swellHeight"], 2
                ),
                "swellPeriod": round(
                    live["swellPeriod"], 1
                ),
                "tideHeight": round(
                    live["tideHeight"], 2
                ),
            }

            isLive = True

        except (
            requests.RequestException,
            ValueError,
            KeyError
        ):

            liveDataError = (
                "Couldn't fetch live conditions right now, "
                "try refreshing the page. You can still "
                "enter values manually."
            )

    return render_template(
        "conditions.html",
        result=result,
        error=error,
        submitted=submitted,
        notification=notification,
        liveDataError=liveDataError,
        isLive=isLive,
    )


@app.route("/preferences", methods=["GET", "POST"])
def preferences():
#this is for the preferences page
    saved = None
    error = None

    if request.method == "POST":

        try:

            unit = request.form["unit"]

            experienceLevel = request.form[
                "experienceLevel"
            ]

            notifEnabled = (
                "notifEnabled" in request.form
            )

            if unit not in ("metric", "imperial"):
                raise ValueError(
                    "Invalid unit selected"
                )

            if experienceLevel not in EXPERIENCE_DEFAULTS:
                raise ValueError(
                    "Invalid experience level selected"
                )

            #fields are optional to fill out, uses default experience level feild if left blank

            minHeight = parseOptionalFloat(
                request.form.get("minHeight")
            )

            maxHeight = parseOptionalFloat(
                request.form.get("maxHeight")
            )

            minPeriod = parseOptionalFloat(
                request.form.get("minPeriod")
            )

            maxPeriod = parseOptionalFloat(
                request.form.get("maxPeriod")
            )

            #validates if info is right

            if minHeight is not None and minHeight < 0:
                raise ValueError(
                    "Min wave height cant be negative"
                )

            if maxHeight is not None and maxHeight < 0:
                raise ValueError(
                    "Max wave height cant be negative"
                )

            if minPeriod is not None and minPeriod < 0:
                raise ValueError(
                    "Min period cant be negative"
                )

            if maxPeriod is not None and maxPeriod < 0:
                raise ValueError(
                    "Max period cant be negative"
                )

            if (
                minHeight is not None
                and maxHeight is not None
                and minHeight > maxHeight
            ):
                raise ValueError(
                    "Min wave height cant be greater than max wave height"
                )

            if (
                minPeriod is not None
                and maxPeriod is not None
                and minPeriod > maxPeriod
            ):
                raise ValueError(
                    "Min period cant be greater than max period"
                )

            #converts imperail to mettric for storage as all calculations are done in metric

            if unit == "imperial":

                if minHeight is not None:
                    minHeight = (
                        minHeight / CONVERSIONRATIO
                    )

                if maxHeight is not None:
                    maxHeight = (
                        maxHeight / CONVERSIONRATIO
                    )

            #fills blanks with defaults

            resolved = resolveHeightAndPeriodRange(
                experienceLevel,
                minHeight,
                maxHeight,
                minPeriod,
                maxPeriod
            )

            #stores all user preference

            session["preferences"] = {

                "unit": unit,

                "experienceLevel": experienceLevel,

                "notifEnabled": notifEnabled,

                "minHeight": resolved["minHeight"],

                "maxHeight": resolved["maxHeight"],

                "minPeriod": resolved["minPeriod"],

                "maxPeriod": resolved["maxPeriod"],
            }

            #preferences are changed, so if conditions match, notification will pop up

            session.pop(
                "lastNotifiedMatch",
                None
            )

            #converts imperial to metric if user selected imperial (everything stored as metric remember)

            displayMinHeight = resolved["minHeight"]

            displayMaxHeight = resolved["maxHeight"]

            if unit == "imperial":

                displayMinHeight = (
                    displayMinHeight
                    * CONVERSIONRATIO
                )

                if displayMaxHeight is not None:

                    displayMaxHeight = (
                        displayMaxHeight
                        * CONVERSIONRATIO
                    )

            #values go to preferences.html

            saved = {

                "unit": unit,

                "experienceLevel": experienceLevel,

                "notifEnabled": notifEnabled,

                "minHeight": round(
                    displayMinHeight,
                    2
                ),

                "maxHeight": (
                    round(displayMaxHeight, 2)
                    if displayMaxHeight is not None
                    else None
                ),

                "heightUnit": (
                    "ft"
                    if unit == "imperial"
                    else "m"
                ),

                "minPeriod": resolved["minPeriod"],

                "maxPeriod": resolved["maxPeriod"],
            }

        except (ValueError, KeyError) as e:

            error = (
                str(e)
                if isinstance(e, ValueError)
                else "Fill in all required fields"
            )

    else:

        #load previous preference to load on preference

        prefs = session.get("preferences")

        if prefs:

            unit = prefs.get("unit", "metric")

            # height is stored in metres, converted if user preference is imperial when displayed

            displayMinHeight = prefs["minHeight"]

            displayMaxHeight = prefs["maxHeight"]

            if unit == "imperial":

                displayMinHeight = (
                    displayMinHeight
                    * CONVERSIONRATIO
                )

                if displayMaxHeight is not None:

                    displayMaxHeight = (
                        displayMaxHeight
                        * CONVERSIONRATIO
                    )

            saved = {

                "unit": unit,

                "experienceLevel": (
                    prefs["experienceLevel"]
                ),

                "notifEnabled": (
                    prefs["notifEnabled"]
                ),

                "minHeight": round(
                    displayMinHeight,
                    2
                ),

                "maxHeight": (
                    round(displayMaxHeight, 2)
                    if displayMaxHeight is not None
                    else None
                ),

                "heightUnit": (
                    "ft"
                    if unit == "imperial"
                    else "m"
                ),

                "minPeriod": prefs["minPeriod"],

                "maxPeriod": prefs["maxPeriod"],
            }

    return render_template(
        "preferences.html",
        saved=saved,
        error=error
    )

#for the guide page
@app.route("/guide")
def guide():
    return render_template("guide.html")

#for the about page
@app.route("/about")
def about():
    return render_template("about.html")

#starts the application
if __name__ == "__main__":
    app.run(debug=True)