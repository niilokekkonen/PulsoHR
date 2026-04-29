# For loading the JSON file ready for writing
# by initializing it with an empty list
import ujson
import time

def load_data():
    # Loading the data from the file
    try:
        with open('data.json', 'r') as file:
            data_from_json = ujson.load(file)
            return data_from_json
            
                
    # If it fails, return an empty list
    # Throws OSError if there is no file to be found, or the operating system fails
    # Throw ValueError incase the file is corrupted or empty
    except (OSError, ValueError):
        file_init = []
        return file_init
    
    
    

            
            