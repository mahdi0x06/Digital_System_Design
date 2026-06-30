import json 
import re
from Box import Box

def parse_asm(file_path):
    asm_dict = {}
    system_info = {
        'inputs': [],
        'registers': [],
        'outputs': [],
        'initial_box': ''
    }

    with open(file_path, 'r') as file:
        for line in file:
            line = line.strip()
            if not line:
                continue

            if line.startswith("INPUT"):
                inputs = re.findall(r'([a-zA-Z0-9_]+)<', line)
                system_info['inputs'].extend(inputs)

            elif line.startswith("REGISTER"):
                registers = re.findall(r'([a-zA-Z0-9_]+)<', line)
                system_info['registers'].extend(registers)

            elif line.startswith("OUTPUT"):
                clean_line = line.replace("OUTPUT", "").rstrip(";")
                outputs = [out.strip() for out in clean_line.split(",") if out.strip()]
                system_info['outputs'].extend(outputs)

            elif line.startswith("INITIAL"):
                parts = line.rstrip(";").split()
                if len(parts) > 1:
                    system_info['initial_box'] = parts[1].strip()

            elif ":" in line and not line.startswith(("INPUT", "REGISTER", "OUTPUT", "INITIAL")):
                line = line.rstrip(";")
                box_name, details = line.split(":", 1)
                box_name = box_name.strip()
                
                box_type = details.split(",")[0].strip()

                braces_content = re.search(r'\{(.*?)\}', details)
                operations_str = braces_content.group(1) if braces_content else ""
                operations = [op.strip() for op in operations_str.split(",") if op.strip()]

                after_braces = details.split("}")[1].strip()
                after_braces = after_braces.lstrip(",").strip()

                next_boxes = {}
                if ":" in after_braces:
                    paths = after_braces.split(",")
                    for p in paths:
                        condition, target = p.split(":")
                        next_boxes[condition.strip()] = target.strip()
                else:
                    if after_braces:
                        next_boxes["default"] = after_braces.strip()
                
                box = Box(box_name, box_type, operations, next_boxes)
                asm_dict[box_name] = box

    return system_info, asm_dict


def sim():
    system_info, circuit = parse_asm("asm_code1.txt")

    with open("data1.json") as file:
       data = json.load(file)
    sim_in = data['simulation_inputs']

    system_state = {}
    for reg in system_info['registers']:
        system_state[reg] = 0
    for inp in system_info['inputs']:
        system_state[inp] = 0
        
    system_state['current_box'] = system_info['initial_box']

    print(f"Initial State Built Dynamically: {system_state}")
    print("-" * 60)
    
    headers = ["Cycle", "Current State"] + system_info['inputs'] + system_info['registers']
    header_str = " | ".join([f"{h:<13}" for h in headers])
    print(header_str)
    print("-" * len(header_str))

    for cycle_data in sim_in:
        for key, value in cycle_data.items():
            if key != 'cycle':
                system_state[key] = value
        
        cycle_num = cycle_data['cycle']
        state_at_start_of_cycle = system_state['current_box']
        
        while True:
            current_box_obj = circuit[system_state['current_box']]
            next_box_name = current_box_obj.execute(system_state)
            system_state['current_box'] = next_box_name
            
            if circuit[next_box_name].box_type == 'STATE':
                break
                
        row_values = [str(cycle_num), state_at_start_of_cycle]
        for inp in system_info['inputs']:
            row_values.append(str(system_state.get(inp, 0)))
        for reg in system_info['registers']:
            row_values.append(str(system_state.get(reg, 0)))
            
        print(" | ".join([f"{val:<13}" for val in row_values]))

sim()