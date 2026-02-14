import blpapi
import csv
from datetime import date, timedelta

# Bloomberg API host and port
HOST = "localhost"
PORT = 8194

# Date range: today to 4 years from now
TODAY = date.today()
END_DATE = TODAY + timedelta(days=4 * 365)


def get_option_chain(session, security):
    """Get full option chain for a security — all strikes, puts & calls, up to END_DATE."""
    service = session.getService("//blp/refdata")
    request = service.createRequest("ReferenceDataRequest")
    request.getElement("securities").appendValue(security)
    request.getElement("fields").appendValue("OPT_CHAIN")

    overrides = request.getElement("overrides")

    ovrd1 = overrides.appendElement()
    ovrd1.setElement("fieldId", "CHAIN_POINTS_OVRD")
    ovrd1.setElement("value", "99999")

    ovrd2 = overrides.appendElement()
    ovrd2.setElement("fieldId", "CHAIN_PUT_CALL_TYPE_OVRD")
    ovrd2.setElement("value", "A")

    ovrd3 = overrides.appendElement()
    ovrd3.setElement("fieldId", "CHAIN_EXP_DT_OVRD")
    ovrd3.setElement("value", END_DATE.strftime("%Y%m%d"))

    session.sendRequest(request)

    symbols = []
    done = False
    while not done:
        ev = session.nextEvent(30000)
        for msg in ev:
            if msg.hasElement("securityData"):
                sec_data = msg.getElement("securityData")
                for i in range(sec_data.numValues()):
                    sec = sec_data.getValueAsElement(i)
                    if sec.hasElement("fieldData"):
                        field_data = sec.getElement("fieldData")
                        if field_data.hasElement("OPT_CHAIN"):
                            chain = field_data.getElement("OPT_CHAIN")
                            for j in range(chain.numValues()):
                                row = chain.getValueAsElement(j)
                                if row.hasElement("Security Description"):
                                    symbols.append(
                                        row.getElementAsString(
                                            "Security Description"
                                        )
                                    )
            elif msg.hasElement("responseError"):
                print(f"Error: {msg.getElement('responseError')}")
        if ev.eventType() == blpapi.Event.RESPONSE:
            done = True
        elif ev.eventType() == blpapi.Event.TIMEOUT:
            print("Timed out waiting for response.")
            done = True
    return symbols


def main():
    # Prompt user for ticker
    ticker = input("Enter ticker (e.g. SPY, AAPL, TSLA): ").strip().upper()
    if not ticker:
        print("No ticker entered. Exiting.")
        return

    # Append " US Equity" if not already a full Bloomberg identifier
    if not any(x in ticker for x in [" Equity", " Index", " Comdty", " Curncy"]):
        security = f"{ticker} US Equity"
    else:
        security = ticker

    options = blpapi.SessionOptions()
    options.setServerHost(HOST)
    options.setServerPort(PORT)

    session = blpapi.Session(options)
    if not session.start():
        print("Failed to start session.")
        return

    if not session.openService("//blp/refdata"):
        print("Failed to open //blp/refdata service.")
        session.stop()
        return

    print(f"\nFetching option chain for: {security}")
    print(f"All strikes, puts & calls, expirations through {END_DATE}\n")

    all_symbols = get_option_chain(session, security)

    if not all_symbols:
        print("No options found. Check if the ticker has listed options.")
        session.stop()
        return

    # Parse expirations
    expirations = set()
    for sym in all_symbols:
        parts = sym.split()
        if len(parts) >= 3:
            expirations.add(parts[2])

    sorted_exp = sorted(
        expirations,
        key=lambda d: (d.split("/")[2], d.split("/")[0], d.split("/")[1]),
    )

    print(f"{'='*60}")
    print(f"Found {len(all_symbols)} option symbols for {security}")
    print(f"{'='*60}")
    print(f"Earliest expiration: {sorted_exp[0]}")
    print(f"Latest expiration:   {sorted_exp[-1]}")
    print(f"Unique expiration dates: {len(sorted_exp)}")
    print(f"\nExpiration breakdown:")
    for exp in sorted_exp:
        count = sum(1 for s in all_symbols if f" {exp} " in s)
        print(f"  {exp} ({count} contracts)")

    # Save to CSV
    output_file = f"option_symbols_{ticker}.csv"
    with open(output_file, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Symbol"])
        for sym in sorted(all_symbols):
            writer.writerow([sym])

    print(f"\nSaved to {output_file}")
    session.stop()


if __name__ == "__main__":
    main()
