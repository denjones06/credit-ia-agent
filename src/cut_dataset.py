import pandas as pd

INPUT = "data/raw/Loan_default_full.csv"
OUTPUT = "data/processed/loan_sample.csv"

N_PER_CLASS = 1000
TARGET = "Default"

def main():
    df = pd.read_csv(INPUT)

    df[TARGET] = df[TARGET].astype(int)

    df_0 = df[df[TARGET] == 0].sample(N_PER_CLASS, random_state=42)
    df_1 = df[df[TARGET] == 1].sample(N_PER_CLASS, random_state=42)

    sample = pd.concat([df_0, df_1]).sample(frac=1, random_state=42)

    sample.to_csv(OUTPUT, index=False)
    print("Dataset creado:", OUTPUT)
    print(sample[TARGET].value_counts())

if __name__ == "__main__":
    main()
