from pathlib import Path
import math
import pandas as pd
from ortools.linear_solver import pywraplp

REQUIRED_COLUMNS = [
    "Product Name",
    "Wood Required",
    "Acrlyic Required",
    "Standard Pen Kit Required",
    "Standard Pencil Kit Required",
    "Fountain Pen Kit Required",
    "Hours Required",
    "Profit",
]

# Common defaults shared by the terminal program and the web interface.
DEFAULTS = {
    "Weekly Hours Max": 30,      # Maximum Hours you'd be wiling to work thru the week
    "Weekly Hours Min": 5,           # Minimum Hours you'd be wiling to work thru the week
    "Available Wood": 30,           # Amount of wood pen blanks you have on hand
    "Available Acrylic": 10,          # Amount of Acrylic pen blanks you have on hand
    "Available Standard Pen Kits": 5,      # Amount of Standard Pen Kits you have on hand
    "Available Standard Pencil Kits": 5,    #Amount of Standard Pencil Kits you have on hand
    "Available Standard Fountain Pen Kits": 4,  #Amount of Standard Fountain Pen Kits you have on hand
    "Minimum Productivity": 5,
}

DATA_PATH = Path(__file__).resolve().parent / "data" / "Products.xlsx"

#function that validates the inported excel file
def validate_product_data(frame):
    
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))

    data = frame[REQUIRED_COLUMNS].copy()
    if data.empty or data.isna().any().any():
        raise ValueError("The Product file must contain rows with no empty required cells.")

    data["Product Name"] = data["Product Name"].astype(str).str.strip()
    if (data["Product Name"] == "").any() or data["Product Name"].duplicated().any():
        raise ValueError("Product Names must be non-empty and unique.")

    for column in REQUIRED_COLUMNS[1:]:
        data[column] = pd.to_numeric(data[column], errors="coerce")
        if data[column].isna().any():
            raise ValueError(f"{column} must contain numeric values only.")
        if not all(math.isfinite(float(value)) for value in data[column]):
            raise ValueError(f"{column} must contain finite values only.")
        if (data[column] < 0).any():
            raise ValueError(f"{column} cannot contain negative values.")
    return data.reset_index(drop=True)







def solve_overtime(frame,  Weekly_Hours_Max, Weekly_Hours_Min,
                   Available_Wood, Available_Acrylic,Available_Standard_Pen_Kits,
                   Available_Standard_Pencil_Kits,Available_Standard_Fountain_Pen_Kits,
                   Minimum_Productivity):
    """Solve the same CBC integer model for the CLI and Streamlit front ends."""
    data = validate_product_data(frame)
    
    #checking all values that must be non negative whole numbers
    for name, value in {
        "Weekly Hours Max": Weekly_Hours_Max,
        "Weekly Hours Min": Weekly_Hours_Min,
        "Available Wood": Available_Wood,
        "Available Acrylic": Available_Acrylic,
        "Available Standard Pen Kits": Available_Standard_Pen_Kits,
        "Available Standard Pencil Kits": Available_Standard_Pencil_Kits,
        "Available Standard Fountain Pen Kits": Available_Standard_Fountain_Pen_Kits,
        "Minimum Productivity": Minimum_Productivity,
    }.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0 or int(value) != value:
            raise ValueError(f"{name} must be a non-negative whole number.")
    
    if Weekly_Hours_Min > Weekly_Hours_Max:
        raise ValueError("Minimum hours pre week cannot exceed maximum hours per week.")

    if Minimum_Productivity > (Available_Standard_Pen_Kits+Available_Standard_Pencil_Kits+Available_Standard_Fountain_Pen_Kits):
        raise ValueError("Minimum number of pens cannot exceed total number of kits avaliable.")

    if Minimum_Productivity > (Available_Wood+Available_Acrylic):
        raise ValueError("Minimum number of pens cannot exceed total number of Blanks avaliable.")
        

    n = len(data)

    #importing the excel data
    Wood_Required = data["Wood Required"].tolist()
    Acrlyic_Required = data["Acrlyic Required"].tolist()
    Standard_Pen_Kit_Required = data["Standard Pen Kit Required"].tolist()
    Standard_Pencil_Kit_Required = data["Standard Pencil Kit Required"].tolist()
    Fountain_Pen_Kit_Required = data["Fountain Pen Kit Required"].tolist()
    Hours_Required = data["Hours Required"].tolist()
    Profit = data["Profit"].tolist()


    solver = pywraplp.Solver.CreateSolver("CBC")
    if solver is None:
        raise RuntimeError("Could not initialize OR-Tools CBC solver.")





    # 1. Decision variables: annual integer overtime hours for each employee.
    x = [solver.IntVar(0, solver.infinity(),  f"x_{i+1}")
         for i in range(n)]

    # 2. Objective: maximize total additional parts manufactured.
    objective = solver.Objective()
    for i in range(n):
        objective.SetCoefficient(x[i], Profit[i])
    objective.SetMaximization()

    # 3. Total hours and wage budget constraints.

    #Matrial Requierments checks
    

    solver.Add( solver.Sum(x[i] * Wood_Required[i] for i in range(n) ) <= Available_Wood )

    solver.Add( solver.Sum(x[i] * Acrlyic_Required[i] for i in range(n) ) <= Available_Acrylic )
    
    solver.Add( solver.Sum(x[i] * Standard_Pen_Kit_Required[i] for i in range(n) ) <= Available_Standard_Pen_Kits )

    solver.Add( solver.Sum(x[i] * Standard_Pencil_Kit_Required[i] for i in range(n) ) <= Available_Standard_Pencil_Kits )

    solver.Add( solver.Sum(x[i] * Fountain_Pen_Kit_Required[i] for i in range(n) ) <= Available_Standard_Fountain_Pen_Kits )

    #must make at least the minimum number of pens set
    solver.Add(solver.Sum(x) >= Minimum_Productivity)
    #must not go over maximum weekly hours
    solver.Add(solver.Sum(Hours_Required[i] * x[i] for i in range(n)) <= Weekly_Hours_Max)

    #must not be bellow minimum hours
    solver.Add(solver.Sum(Hours_Required[i] * x[i] for i in range(n)) >= Weekly_Hours_Min)

    # 5. Solve, and never read decision values if no optimal solution was found.
    status = solver.Solve()
    if status != pywraplp.Solver.OPTIMAL:
        return {"status": "No proven optimal solution", "table": None}

    allocated = [int(round(variable.solution_value())) for variable in x]
    results = data[["Product Name"]].copy()
    results["Number To Produce"] = allocated
    results["Profit"] = [Profit[i] * allocated[i] for i in range(n)]
    

    return {
        "status": "Optimal",
        "table": results,
        "total_Product": int(sum(allocated)),
        "Total Hours Worked": round(sum([allocated[i]*Hours_Required[i] for i in range(n)]),1),
        "total Profit" : round(sum([Profit[i] * allocated[i] for i in range(n)]),2),
        
    }





def prompt_value(label, default, value_type):
    """Use Enter to accept defaults; supports repeatable classroom tests."""
    raw = input(f"{label} [{default}]: ").strip()
    return value_type(raw) if raw else default


def main():
    """Command-line interface used only in Stage A."""
    print("\nOTMaster | Standalone Python optimization\n")
    df = pd.read_excel(DATA_PATH)
    print(f"Loaded {len(df)} Product records from {DATA_PATH.name}.\n")
    params = {
        "Weekly_Hours_Max": prompt_value("Maxmimum Weekly hours", DEFAULTS["Weekly Hours Max"], int),
        "Weekly_Hours_Min": prompt_value("Minimum Weekly hours", DEFAULTS["Weekly Hours Min"], int),
        "Available_Wood": prompt_value("Available Wooden Blanks", DEFAULTS["Available Wood"], int),
        "Available_Acrylic": prompt_value("Available Acrylic Blanks", DEFAULTS["Available Acrylic"], int),
        "Available_Standard_Pen_Kits": prompt_value("Available Standard Pen Kits", DEFAULTS["Available Standard Pen Kits"], int),
        "Available_Standard_Pencil_Kits": prompt_value("Available Standard Pencil Kits", DEFAULTS["Available Standard Pencil Kits"], int),
        "Available_Standard_Fountain_Pen_Kits": prompt_value("Available Fountain Pen Kits", DEFAULTS["Available Standard Fountain Pen Kits"], int),
        "Minimum_Productivity": prompt_value("Minimum number of Products Produced in the week", DEFAULTS["Minimum Productivity"], int),


    }
    answer = solve_overtime(df, **params)
    print("\nSolver status:", answer["status"])
    if answer["table"] is not None:
        print(answer["table"].to_string(index=False))
        print(f"\nNumber of Products Produced: {answer['total_Product']:,} products")
        print(f"The number of hours worked: {answer['Total Hours Worked']:,} hours")
        print(f"The total profit: {answer['total Profit']:,} $")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(f"Input error: {exc}")