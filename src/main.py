import pandas as pd

def load_data(file_path):
    """
    Load data from a CSV file into a pandas DataFrame.

    Parameters:
    file_path (str): The path to the CSV file.

    Returns:
    pd.DataFrame: A DataFrame containing the loaded data.
    """
    try:
        data = pd.read_csv(file_path)
        return data
    except FileNotFoundError:
        print(f"Error: The file at {file_path} was not found.")
        return None
    except pd.errors.EmptyDataError:
        print("Error: The file is empty.")
        return None
    except pd.errors.ParserError:
        print("Error: There was a parsing error while reading the file.")
        return None

if __name__ == "__main__":
    input_file = "data/output.csv"
    df = load_data(input_file)
    if df is not None:
        # trim whitespace from column names
        df.columns = df.columns.str.strip()
        # split the data by "-"
        df = df['user_membership_id'].str.split('-', expand=True)
        # first column is membership_type, second column is sequence_number, third column is year
        df.columns = ['membership_type', 'sequence_number', 'year']
        df['sequence_number'] = pd.to_numeric(df['sequence_number'], errors='raise')
        # return the largest sequence number in the data
        largest_sequence_number = df['sequence_number'].max()
        print(df.head())
        print(f"Largest sequence number: {largest_sequence_number}")
        # sort the data by sequence_number in descending order
        df = df.sort_values(by='sequence_number', ascending=False)
        # save the data to a new CSV file
        output_file = "data/processed_data.csv"
        df.to_csv(output_file, index=False)