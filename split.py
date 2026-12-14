def count_section_lines(filename):
    print("Scanning file to count raw lines per section...\n")
    current_section = "HEADER DATA"
    section_counts = {current_section: 0}
    
    with open(filename, "r") as file:
        for line in file:
            line = line.strip()
            
            # Ignore purely blank lines and comment lines
            if not line or (line.startswith('@!') and 'BEGIN' not in line):
                continue
                
            # If we hit ANY variation of a zero-delimiter, switch sections
            if line.startswith('0 /') or line == '0' or line.startswith('0,'):
                current_section = line.upper()
                if current_section not in section_counts:
                    section_counts[current_section] = 0
                continue
                
            # If it's a @! BEGIN sub-block, treat it as a new section
            if line.startswith('@! BEGIN'):
                current_section = line.upper()
                if current_section not in section_counts:
                    section_counts[current_section] = 0
                continue
                
            section_counts[current_section] += 1

    print("--- RAW LINE COUNTS PER SECTION ---")
    for section, count in section_counts.items():
        if count > 0:
            # Clean up the long labels for terminal readability
            clean_label = section.split(', ')[-1] if ', BEGIN' in section else section
            print(f"{clean_label}: {count} raw lines")

count_section_lines('grid.raw')
def peek_branches(filename):
    with open(filename, 'r') as file:
        in_branch = False
        count = 0
        for line in file:
            if 'BEGIN BRANCH DATA' in line.upper():
                in_branch = True
                print("--- FIRST 5 RAW BRANCH LINES ---")
                continue
                
            if in_branch:
                # repr() reveals any hidden tabs, quotes, or weird spaces
                print(repr(line.strip())) 
                count += 1
                if count >= 5:
                    break

peek_branches('grid.raw')