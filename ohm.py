
# =====================================================
#          ELECTRICAL ENGINEERING TOOLKIT
#                     VERSION 1.0
# =====================================================

def get_number(prompt):
    """Collect and validate numerical input."""
    while True:
        try:
            value = float(input(prompt))
            return value
        except ValueError:
            print("Invalid input! Please enter a number.")


def ohms_law():
    print("\n--- OHM'S LAW CALCULATOR ---")
    print("1. Calculate Voltage")
    print("2. Calculate Current")
    print("3. Calculate Resistance")

    choice = input("Select an option: ")

    if choice == "1":
        current = get_number("Current (A): ")
        resistance = get_number("Resistance (Ohms): ")
        voltage = current * resistance
        print(f"Voltage = {voltage:.2f} V")

    elif choice == "2":
        voltage = get_number("Voltage (V): ")
        resistance = get_number("Resistance (Ohms): ")

        if resistance == 0:
            print("Error: Resistance cannot be zero.")
        else:
            current = voltage / resistance
            print(f"Current = {current:.2f} A")

    elif choice == "3":
        voltage = get_number("Voltage (V): ")
        current = get_number("Current (A): ")

        if current == 0:
            print("Error: Current cannot be zero.")
        else:
            resistance = voltage / current
            print(f"Resistance = {resistance:.2f} Ohms")

    else:
        print("Invalid option.")


def electrical_power():
    print("\n--- ELECTRICAL POWER CALCULATOR ---")
    print("1. Calculate Power")
    print("2. Calculate Voltage")
    print("3. Calculate Current")

    choice = input("Select an option: ")

    if choice == "1":
        voltage = get_number("Voltage (V): ")
        current = get_number("Current (A): ")
        power = voltage * current
        print(f"Power = {power:.2f} W")

    elif choice == "2":
        power = get_number("Power (W): ")
        current = get_number("Current (A): ")

        if current == 0:
            print("Error: Current cannot be zero.")
        else:
            voltage = power / current
            print(f"Voltage = {voltage:.2f} V")

    elif choice == "3":
        power = get_number("Power (W): ")
        voltage = get_number("Voltage (V): ")

        if voltage == 0:
            print("Error: Voltage cannot be zero.")
        else:
            current = power / voltage
            print(f"Current = {current:.2f} A")

    else:
        print("Invalid option.")


def resistance_calculator():
    print("\n--- RESISTANCE CALCULATOR ---")
    print("1. Series Resistance")
    print("2. Parallel Resistance")

    choice = input("Select an option: ")

    if choice == "1":
        resistors = get_number("Number of resistors: ")

        if not resistors.is_integer() or resistors <= 0:
            print("Enter a positive whole number.")
            return

        total = 0

        for i in range(int(resistors)):
            resistance = get_number(f"Enter R{i + 1} (Ohms): ")
            total += resistance

        print(f"Total Series Resistance = {total:.2f} Ohms")

    elif choice == "2":
        resistors = get_number("Number of resistors: ")

        if not resistors.is_integer() or resistors <= 0:
            print("Enter a positive whole number.")
            return

        reciprocal_sum = 0
        valid = True

        for i in range(int(resistors)):
            resistance = get_number(f"Enter R{i + 1} (Ohms): ")

            if resistance <= 0:
                print("Resistance must be positive.")
                valid = False
                break

            reciprocal_sum += 1 / resistance

        if valid:
            total = 1 / reciprocal_sum
            print(f"Total Parallel Resistance = {total:.2f} Ohms")

    else:
        print("Invalid option.")


def energy_calculator():
    print("\n--- ENERGY CONSUMPTION CALCULATOR ---")

    power = get_number("Appliance power (Watts): ")
    hours = get_number("Hours of use: ")

    if power < 0 or hours < 0:
        print("Power and hours cannot be negative.")
        return

    energy = (power * hours) / 1000

    print(f"Energy consumed = {energy:.2f} kWh")


def voltage_divider():
    print("\n--- VOLTAGE DIVIDER CALCULATOR ---")

    supply = get_number("Supply voltage (V): ")
    r1 = get_number("Resistance R1 (Ohms): ")
    r2 = get_number("Resistance R2 (Ohms): ")

    if r1 < 0 or r2 < 0 or r1 + r2 == 0:
        print("Invalid resistance values.")
        return

    output = supply * (r2 / (r1 + r2))

    print(f"Output Voltage = {output:.2f} V")


def unit_converter():
    print("\n--- ELECTRICAL UNIT CONVERTER ---")
    print("1. Volts to Millivolts")
    print("2. Millivolts to Volts")
    print("3. Amps to Milliamps")
    print("4. Milliamps to Amps")
    print("5. Ohms to Kilo-ohms")
    print("6. Kilo-ohms to Ohms")

    choice = input("Select an option: ")
    value = get_number("Enter value: ")

    conversions = {
        "1": (value * 1000, "mV"),
        "2": (value / 1000, "V"),
        "3": (value * 1000, "mA"),
        "4": (value / 1000, "A"),
        "5": (value / 1000, "kOhms"),
        "6": (value * 1000, "Ohms")
    }

    if choice in conversions:
        result, unit = conversions[choice]
        print(f"Converted value = {result:.2f} {unit}")
    else:
        print("Invalid option.")


def main():

    while True:
        print("\n" + "=" * 48)
        print("       ELECTRICAL ENGINEERING TOOLKIT")
        print("                 VERSION 1.0")
        print("=" * 48)

        print("1. Ohm's Law Calculator")
        print("2. Electrical Power Calculator")
        print("3. Resistance Calculator")
        print("4. Energy Consumption Calculator")
        print("5. Voltage Divider Calculator")
        print("6. Electrical Unit Converter")
        print("7. Exit")

        choice = input("\nSelect a module (1-7): ")

        if choice == "1":
            ohms_law()
        elif choice == "2":
            electrical_power()
        elif choice == "3":
            resistance_calculator()
        elif choice == "4":
            energy_calculator()
        elif choice == "5":
            voltage_divider()
        elif choice == "6":
            unit_converter()
        elif choice == "7":
            print("\nThank you for using Electrical Engineering Toolkit!")
            print("Closing application...")
            break
        else:
            print("\nInvalid selection. Choose between 1 and 7.")


# Start the application
if __name__ == "__main__":
    main()
