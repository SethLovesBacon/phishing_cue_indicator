import pandas as pd
import math


def main():
    df = pd.read_csv('emails.csv')
    #print(df.head(10))
    print(df.iloc[0, 1])

main()
