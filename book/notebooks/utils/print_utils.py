def print_first_n_chars(text, n=100):
    print(text[:n] + ("..." if len(text) > n else ""))

def mask(text, mask_char="*", first_n_chars=4):
    return text[:first_n_chars] + mask_char * (len(text) - first_n_chars)

def print_first_n_lines(text, n=10):
    for line in text.splitlines()[:n]:
        print(line)
