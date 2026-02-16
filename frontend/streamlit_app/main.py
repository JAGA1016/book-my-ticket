from __future__ import annotations

from decimal import Decimal
from typing import Any

import pandas as pd
import streamlit as st
from streamlit_option_menu import option_menu

from api_client import APIClient, APIError, get_api_base_url


def _init_state() -> None:
    defaults: dict[str, Any] = {
        "active_page": "user_or_st_master",
        "check_user": 0,
        "check_station_master": 0,
        # Auth/session
        "api_base_url": get_api_base_url(),
        "token": None,
        "role": None,  # "user" | "manager"
        "me": None,
        # Convenience for existing UI flow
        "c_id": None,
        "c_email": None,
        "c_pwd": None,
        # Booking details page
        "last_booked_tickets": None,
        # Compatibility with previous "view details" page
        "userId": "",
        "password": "",
        "passenger": 0,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _client(token: str | None = None) -> APIClient:
    base = str(st.session_state.api_base_url or get_api_base_url()).rstrip("/")
    active_token = token if token is not None else st.session_state.token
    return APIClient(base_url=base, token=active_token)


@st.cache_data(ttl=60)
def _cached_stations(api_base_url: str) -> list[dict[str, Any]]:
    return list(APIClient(base_url=api_base_url).get("/stations") or [])


@st.cache_data(ttl=60)
def _cached_trains(api_base_url: str) -> list[dict[str, Any]]:
    return list(APIClient(base_url=api_base_url).get("/trains") or [])


def _stations() -> list[dict[str, Any]]:
    return _cached_stations(str(st.session_state.api_base_url or get_api_base_url()).rstrip("/"))


def _station_maps() -> tuple[dict[int, dict[str, Any]], dict[str, int]]:
    stations = _stations()
    by_id = {int(s["station_id"]): s for s in stations}
    by_name = {str(s["name"]): int(s["station_id"]) for s in stations}
    return by_id, by_name


def _trains() -> list[dict[str, Any]]:
    return _cached_trains(str(st.session_state.api_base_url or get_api_base_url()).rstrip("/"))


def _train_label(t: dict[str, Any]) -> str:
    return f'{t["train_no"]} — {t["name"]}'


def _set_page(name: str) -> None:
    st.session_state.active_page = name


def cb_user_home() -> None:
    _set_page("user_home")


def cb_station_master_home() -> None:
    _set_page("station_master_home")


def cb_authentication() -> None:
    _set_page("authentication")


def cb_user_login() -> None:
    st.session_state.check_user = 1
    st.session_state.check_station_master = 0
    _set_page("authentication")


def cb_station_master_login() -> None:
    st.session_state.check_user = 0
    st.session_state.check_station_master = 1
    _set_page("authentication")


def cb_user_or_st_master() -> None:
    _set_page("user_or_st_master")


def cb_book_ticket_details(tickets: list[dict[str, Any]] | None) -> None:
    st.session_state.last_booked_tickets = tickets
    _set_page("book_ticket")


def _logout() -> None:
    st.session_state.token = None
    st.session_state.role = None
    st.session_state.me = None
    st.session_state.c_id = None
    st.session_state.c_email = None
    st.session_state.c_pwd = None
    st.session_state.last_booked_tickets = None
    cb_user_or_st_master()


def _render_api_settings() -> None:
    with st.sidebar:
        st.caption("Backend API")
        st.text_input("API_BASE_URL", key="api_base_url", help="Example: http://localhost:8000")
        if st.session_state.token:
            st.caption(f'Authenticated as: {st.session_state.role}')
            st.button("Logout", on_click=_logout)


def _show_api_error(e: APIError) -> None:
    if e.status_code == 0:
        st.error(e.detail)
    else:
        st.error(f"{e.detail} (HTTP {e.status_code})")


def _require_login(expected_role: str | None = None) -> bool:
    if not st.session_state.token:
        st.info("Please login to continue.")
        st.button("Go to Login", on_click=cb_user_login)
        return False
    if expected_role and st.session_state.role != expected_role:
        st.error("You do not have permission to view this page.")
        return False
    return True


def _estimate_fare(train_no: int, src_station_id: int, dest_station_id: int) -> int | None:
    """
    Best-effort fare estimation using cumulative fares from /trains/{train_no}/schedule.
    Backend booking uses the same fare concept (dest_fare - src_fare).
    """
    try:
        stops = _client(token=st.session_state.token).get(f"/trains/{train_no}/schedule") or []
        src_stop = next((s for s in stops if int(s["curr_station_id"]) == int(src_station_id)), None)
        dest_stop = next((s for s in stops if int(s["curr_station_id"]) == int(dest_station_id)), None)
        if not src_stop or not dest_stop:
            return None

        def _dec(v: Any) -> Decimal:
            if isinstance(v, Decimal):
                return v
            if isinstance(v, (int, float)):
                return Decimal(str(v))
            return Decimal(str(v))

        fare = _dec(dest_stop["fare"]) - _dec(src_stop["fare"])
        return int(fare.to_integral_value())
    except APIError:
        return None
    except Exception:
        return None


def authentication() -> None:
    st.sidebar.button("Home page", on_click=cb_user_or_st_master)
    _render_api_settings()

    if st.session_state.check_user:
        st.subheader("Login or Signup")
        tab1, tab2 = st.tabs(["Login", "Sign up"])

        with tab1:
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            if st.button("Login", disabled=not (email and password)):
                try:
                    token = _client(token=None).post(
                        "/auth/login",
                        json_body={"identifier": email, "password": password},
                    )
                    st.session_state.token = token["access_token"]
                    st.session_state.role = token["role"]
                    st.session_state.c_email = email
                    st.session_state.c_pwd = password
                    me = _client().get("/auth/me")
                    st.session_state.me = me
                    st.session_state.c_id = (me.get("user") or {}).get("username")
                    st.success(f"Logged in as {st.session_state.c_id or email}")
                    cb_user_home()
                    st.rerun()
                except APIError as e:
                    _show_api_error(e)

        with tab2:
            st.subheader("Create New Account")
            username = st.text_input("User Name", key="signup_username")
            email = st.text_input("Email", key="signup_email")
            password = st.text_input("Password", type="password", key="signup_password")
            age = st.number_input("Age", min_value=1, max_value=100, value=18, step=1)
            mobile = st.text_input("Mobile", key="signup_mobile")

            if st.button("Sign up", disabled=not (username and email and password and mobile)):
                try:
                    _client(token=None).post(
                        "/auth/register",
                        json_body={
                            "username": username,
                            "email": email,
                            "password": password,
                            "age": int(age),
                            "mobile_no": mobile,
                        },
                    )
                    st.success("Account created. Please login.")
                except APIError as e:
                    _show_api_error(e)

    elif st.session_state.check_station_master:
        st.subheader("Manager Login")
        manager_username = st.text_input("station_master ID")
        password = st.text_input("Password", type="password")
        if st.button("Login", disabled=not (manager_username and password)):
            try:
                token = _client(token=None).post(
                    "/auth/login",
                    json_body={"identifier": manager_username, "password": password},
                )
                st.session_state.token = token["access_token"]
                st.session_state.role = token["role"]
                st.session_state.c_id = manager_username
                st.session_state.c_pwd = password
                st.session_state.me = _client().get("/auth/me")
                if st.session_state.role != "manager":
                    st.error("This account is not a manager account.")
                    _logout()
                    return
                st.success(f"Logged in as manager: {manager_username}")
                cb_station_master_home()
                st.rerun()
            except APIError as e:
                _show_api_error(e)


def user_home() -> None:
    if not _require_login(expected_role="user"):
        return

    _render_api_settings()
    st.sidebar.button("Home", on_click=cb_user_home)

    me = st.session_state.me or {}
    username = ((me.get("user") or {}).get("username")) or st.session_state.c_id or "User"
    st.header(f"Welcome {username}")

    tab1, tab2, tab3, tab4 = st.tabs(["Train Schedule", "Book ticket", "Cancel Ticket", "My Bookings"])

    by_id, by_name = _station_maps()
    station_names = sorted(by_name.keys())

    with tab1:
        if not station_names:
            st.warning("No stations found. Please ask a manager to add stations.")
        src_name = st.selectbox("Source station", [None] + station_names, index=0)
        dest_name = st.selectbox("Destination station", [None] + station_names, index=0)
        journey_date = st.date_input("Date")

        if st.button("Search trains"):
            if not src_name or not dest_name:
                st.error("Please select both source and destination stations.")
            else:
                try:
                    results = _client().get(
                        "/trains/search",
                        params={
                            "src_station_id": int(by_name[src_name]),
                            "dest_station_id": int(by_name[dest_name]),
                            "date": journey_date.isoformat(),
                        },
                    )
                    rows: list[dict[str, Any]] = []
                    for r in results or []:
                        t = r.get("train") or {}
                        avail = r.get("availability") or {}
                        rows.append(
                            {
                                "train_no": t.get("train_no"),
                                "train_name": t.get("name"),
                                "available_AC": avail.get("AC", 0),
                                "available_NON-AC": avail.get("NON-AC", 0),
                                "total_seats": t.get("total_seats"),
                                "week_days": ", ".join(t.get("week_days") or []),
                            }
                        )
                    if rows:
                        st.table(pd.DataFrame(rows))
                    else:
                        st.info("No trains found for the selected route/date.")
                except APIError as e:
                    _show_api_error(e)

    with tab2:
        if not station_names:
            st.warning("No stations found. Please ask a manager to add stations.")
        src_name = st.selectbox("Source", [None] + station_names, index=0, key="book_src")
        dest_name = st.selectbox("Destination", [None] + station_names, index=0, key="book_dest")
        journey_date = st.date_input("Journey date", key="book_date")

        train_options = _trains()
        train_labels = [_train_label(t) for t in train_options]
        train_label = st.selectbox("Train", [None] + train_labels, index=0, key="book_train")

        train_no = None
        if train_label:
            train_no = int(train_label.split("—", 1)[0].strip())

        no_passengers = st.number_input("No. of passengers", min_value=1, max_value=6, value=1, step=1)
        passengers: list[dict[str, Any]] = []
        for i in range(int(no_passengers)):
            st.write(f"Passenger {i + 1}")
            c1, c2, c3 = st.columns(3)
            with c1:
                name = st.text_input("Name", key=f"p_name_{i}")
            with c2:
                age = st.number_input("Age", min_value=1, max_value=100, value=18, step=1, key=f"p_age_{i}")
            with c3:
                seat_type = st.selectbox("Seat type", ["AC", "NON-AC"], key=f"p_seat_{i}")
            passengers.append({"name": name, "age": int(age), "seat_type": seat_type})

        if src_name and dest_name and train_no:
            est = _estimate_fare(train_no, int(by_name[src_name]), int(by_name[dest_name]))
            if est is not None:
                st.subheader(f"Estimated fare: {est} per passenger (total {est * int(no_passengers)})")

        if st.button("Book"):
            if not (src_name and dest_name and train_no):
                st.error("Please select source, destination, and train.")
            elif any(not p["name"] for p in passengers):
                st.error("Please enter all passenger names.")
            else:
                try:
                    resp = _client().post(
                        "/tickets/book",
                        json_body={
                            "train_no": int(train_no),
                            "src_station_id": int(by_name[src_name]),
                            "dest_station_id": int(by_name[dest_name]),
                            "journey_date": journey_date.isoformat(),
                            "passengers": passengers,
                        },
                    )
                    tickets = (resp or {}).get("tickets") or []
                    st.success("Booking successful.")
                    st.button("View details", on_click=cb_book_ticket_details, args=[tickets])
                except APIError as e:
                    _show_api_error(e)

    with tab3:
        st.subheader("Cancel your booking")
        pnr = st.number_input("Enter PNR no.", min_value=1, max_value=10_000_000, value=1000, step=1)

        if st.button("Fetch ticket"):
            try:
                t = _client().get(f"/tickets/pnr/{int(pnr)}")
                st.table(pd.DataFrame([t]))
            except APIError as e:
                _show_api_error(e)

        if st.button("Cancel Ticket"):
            try:
                resp = _client().post(f"/tickets/{int(pnr)}/cancel")
                st.success(f"Cancelled. Status: {resp.get('status')}")
            except APIError as e:
                _show_api_error(e)

    with tab4:
        try:
            rows = _client().get("/users/me/bookings") or []
            if rows:
                st.table(pd.DataFrame(rows))
            else:
                st.info("No bookings yet.")
        except APIError as e:
            _show_api_error(e)


def station_master_home() -> None:
    if not _require_login(expected_role="manager"):
        return

    _render_api_settings()
    st.header("Hello Manager")

    tab1, tab2 = st.tabs(["Add Station", "Add Schedule"])

    with tab1:
        c1, c2, c3 = st.columns(3)
        with c1:
            st_name = st.text_input("Station name", key="add_station_name")
        with c2:
            city = st.text_input("City", key="add_station_city")
        with c3:
            state = st.text_input("State", key="add_station_state")

        if st.button("Add station", disabled=not (st_name and city and state)):
            try:
                _client().post(
                    "/manager/stations",
                    json_body={"name": st_name, "city": city, "state": state},
                )
                st.success("Station created.")
                _cached_stations.clear()  # refresh cache
                st.table(pd.DataFrame(_stations()))
            except APIError as e:
                _show_api_error(e)

    with tab2:
        stations = _stations()
        by_id, by_name = _station_maps()
        station_names = sorted(by_name.keys())

        train_name = st.text_input("Train name", key="mgr_train_name")
        week_days = st.multiselect(
            "Select days",
            ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
            key="mgr_week_days",
        )
        in_stations = st.multiselect("Select ordered stations", station_names, key="mgr_stations")

        overwrite = st.checkbox("Overwrite existing train (replaces schedules/seats)", value=False)

        c1, c2 = st.columns(2)
        with c1:
            ac_seat = st.number_input("AC seats", min_value=0, max_value=500, value=0, step=1)
        with c2:
            nonac_seat = st.number_input("NON-AC seats", min_value=0, max_value=500, value=0, step=1)

        seats: list[dict[str, Any]] = []
        seat_no = 1
        for _ in range(int(ac_seat)):
            seats.append({"seat_no": seat_no, "seat_type": "AC"})
            seat_no += 1
        for _ in range(int(nonac_seat)):
            seats.append({"seat_no": seat_no, "seat_type": "NON-AC"})
            seat_no += 1

        arrivals: list[dict[str, Any]] = []
        departures: list[dict[str, Any]] = []
        fares: list[float] = []

        for i, st_name in enumerate(in_stations):
            st.subheader(st_name)

            st.write("Arrival details")
            a1, a2 = st.columns(2)
            with a1:
                arr_day = st.number_input("Day (arrival)", min_value=1, max_value=7, value=1, step=1, key=f"arr_day_{i}")
            with a2:
                arr_time = st.time_input("Arrival time", key=f"arr_time_{i}")

            st.write("Departure details")
            d1, d2 = st.columns(2)
            with d1:
                dep_day = st.number_input(
                    "Day (departure)", min_value=1, max_value=7, value=1, step=1, key=f"dep_day_{i}"
                )
            with d2:
                dep_time = st.time_input("Departure time", key=f"dep_time_{i}")

            fare = st.number_input("Cumulative fare at this stop", min_value=0.0, value=0.0, step=1.0, key=f"fare_{i}")

            arrivals.append({"day": int(arr_day), "time": arr_time.strftime("%H:%M:%S")})
            departures.append({"day": int(dep_day), "time": dep_time.strftime("%H:%M:%S")})
            fares.append(float(fare))

        if st.button("Add schedule"):
            if not train_name.strip():
                st.error("Train name is required.")
            elif not week_days:
                st.error("Please select at least one weekday.")
            elif len(in_stations) < 2:
                st.error("Please select at least two stations in order.")
            elif not seats:
                st.error("Please add at least one seat.")
            else:
                try:
                    station_ids = [int(by_name[n]) for n in in_stations]
                    resp = _client().post(
                        "/manager/schedules",
                        json_body={
                            "train_name": train_name.strip(),
                            "week_days": week_days,
                            "station_ids": station_ids,
                            "arrivals": arrivals,
                            "departures": departures,
                            "fares": fares,
                            "seats": seats,
                            "overwrite_existing": bool(overwrite),
                        },
                    )
                    st.success("Schedule created.")
                    train = (resp or {}).get("train")
                    schedule = (resp or {}).get("schedule") or []
                    if train:
                        st.subheader("Train")
                        st.table(pd.DataFrame([train]))
                    if schedule:
                        st.subheader("Schedule")
                        st.table(pd.DataFrame(schedule))
                    _cached_trains.clear()
                except APIError as e:
                    _show_api_error(e)


def book_ticket() -> None:
    if not _require_login(expected_role="user"):
        return

    _render_api_settings()
    st.sidebar.button("Home", on_click=cb_user_home)
    st.header("Tickets booked")

    tickets = st.session_state.last_booked_tickets or []
    if tickets:
        st.table(pd.DataFrame(tickets))
    else:
        st.info("No recent booking details to show. Please book tickets first.")


def user_or_st_master() -> None:
    _render_api_settings()
    st.title("Railway reservation system")
    st.header("BOOK MY TICKET")

    with st.sidebar:
        selected = option_menu("Railway App", ["PNR Status", "Login"], icons=["search", "person"], menu_icon="app")

    if selected == "PNR Status":
        if not st.session_state.token:
            st.info("PNR lookup requires authentication. Please login first.")
            st.button("Go to Login", on_click=cb_user_login)
            return

        pnr_no = st.number_input("PNR no.", min_value=1, max_value=10_000_000, value=1000, step=1)
        if st.button("Check PNR"):
            try:
                t = _client().get(f"/tickets/pnr/{int(pnr_no)}")
                st.table(pd.DataFrame([t]))
            except APIError as e:
                _show_api_error(e)

    if selected == "Login":
        st.subheader("Are you a user or station master?")
        c1, c2 = st.columns(2)
        with c1:
            st.button("User", on_click=cb_user_login)
        with c2:
            st.button("Railway manager", on_click=cb_station_master_login)


_init_state()

if st.session_state.active_page == "user_home":
    user_home()
elif st.session_state.active_page == "station_master_home":
    station_master_home()
elif st.session_state.active_page == "authentication":
    authentication()
elif st.session_state.active_page == "user_or_st_master":
    user_or_st_master()
elif st.session_state.active_page == "book_ticket":
    book_ticket()

