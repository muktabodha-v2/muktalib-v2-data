import argparse

parser = argparse.ArgumentParser(description="Replace {} placeholders at line starts with lines from a text file.")
parser.add_argument("htm", help="Path to the HTM file")
parser.add_argument("txt", help="Path to the text file with replacement lines")
args = parser.parse_args()

with open(args.txt) as f:
    replacements = [line.rstrip("\n") for line in f]

with open(args.htm) as f:
    htm_lines = f.readlines()

idx = 0
out_lines = []
for line in htm_lines:
    if line.startswith("{}"):
        if idx < len(replacements):
            out_lines.append("{" + replacements[idx] + "}" + line[2:])
            idx += 1
        else:
            out_lines.append(line)
    else:
        out_lines.append(line)

with open(args.htm, "w") as f:
    f.writelines(out_lines)

print(f"Replaced {idx} placeholder(s).")
