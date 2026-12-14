import csv

def complete(rawfile, csvfile):
    with open(rawfile, "r") as file, open(csvfile, 'w', newline='') as csvfile_fd:
        fd = csv.writer(csvfile_fd)
        
        for line in file:
            columns = line.strip().split(',')
            fd.writerow(columns)
        
complete("grid.raw", "grid.csv")