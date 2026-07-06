import sys
import os

def read_aag(file_path):
    with open(file_path, 'r') as f:
        lines = [line.strip() for line in f if line.strip()]
    
    header = lines[0].split()
    M, I, L, O, A = map(int, header[1:6])
    
    inputs = []
    outputs = []
    ands = []
    
    idx = 1
    for _ in range(I):
        inputs.append(int(lines[idx]))
        idx += 1
        
    for _ in range(L):
        idx += 1
        
    for _ in range(O):
        outputs.append(int(lines[idx]))
        idx += 1
        
    for _ in range(A):
        parts = list(map(int, lines[idx].split()))
        ands.append((parts[0], parts[1], parts[2]))
        idx += 1
        
    return M, I, L, O, A, inputs, outputs, ands

def optimize_aig(M, I, L, O, A, inputs, outputs, ands):
    var_map = {0: 0}
    for inp in inputs:
        var = inp >> 1
        var_map[var] = var
        
    strash_table = {}
    new_ands = []
    next_var = I + 1
    
    for lhs, rhs0, rhs1 in ands:
        old_var = lhs >> 1
        
        m_rhs0 = (var_map[rhs0 >> 1] << 1) ^ (rhs0 & 1)
        m_rhs1 = (var_map[rhs1 >> 1] << 1) ^ (rhs1 & 1)
        
        if m_rhs0 == 0 or m_rhs1 == 0:
            var_map[old_var] = 0
            continue
        if m_rhs0 == 1:
            var_map[old_var] = m_rhs1 >> 1
            continue
        if m_rhs1 == 1:
            var_map[old_var] = m_rhs0 >> 1
            continue
        if m_rhs0 == m_rhs1:
            var_map[old_var] = m_rhs0 >> 1
            continue
        if m_rhs0 == (m_rhs1 ^ 1):
            var_map[old_var] = 0
            continue
            
        if m_rhs0 > m_rhs1:
            m_rhs0, m_rhs1 = m_rhs1, m_rhs0
            
        key = (m_rhs0, m_rhs1)
        if key in strash_table:
            var_map[old_var] = strash_table[key] >> 1
        else:
            new_lhs = next_var << 1
            strash_table[key] = new_lhs
            var_map[old_var] = next_var
            new_ands.append((new_lhs, m_rhs0, m_rhs1))
            next_var += 1
            
    new_outputs = []
    for out in outputs:
        m_out = (var_map[out >> 1] << 1) ^ (out & 1)
        new_outputs.append(m_out)

    used_vars = set()
    for out in new_outputs:
        used_vars.add(out >> 1)
        
    def mark_used(var):
        if var <= I or var == 0:
            return
        for and_gate in new_ands:
            if (and_gate[0] >> 1) == var:
                r0_var = and_gate[1] >> 1
                r1_var = and_gate[2] >> 1
                if r0_var not in used_vars:
                    used_vars.add(r0_var)
                    mark_used(r0_var)
                if r1_var not in used_vars:
                    used_vars.add(r1_var)
                    mark_used(r1_var)
                break

    for out in list(used_vars):
        mark_used(out)
        
    final_ands = []
    final_var_map = {0: 0}
    for inp in inputs:
        final_var_map[inp >> 1] = inp >> 1
        
    final_next_var = I + 1
    for and_gate in new_ands:
        old_var = and_gate[0] >> 1
        if old_var in used_vars:
            r0 = and_gate[1]
            r1 = and_gate[2]
            
            f_r0 = (final_var_map[r0 >> 1] << 1) ^ (r0 & 1)
            f_r1 = (final_var_map[r1 >> 1] << 1) ^ (r1 & 1)
            
            new_lhs = final_next_var << 1
            final_var_map[old_var] = final_next_var
            final_ands.append((new_lhs, f_r0, f_r1))
            final_next_var += 1
            
    final_outputs = []
    for out in new_outputs:
        f_out = (final_var_map[out >> 1] << 1) ^ (out & 1)
        final_outputs.append(f_out)
        
    new_M = final_next_var - 1
    new_A = len(final_ands)
    
    return new_M, I, L, O, new_A, inputs, final_outputs, final_ands

def write_aag(file_path, M, I, L, O, A, inputs, outputs, ands):
    with open(file_path, 'w') as f:
        f.write(f"aag {M} {I} {L} {O} {A}\n")
        for inp in inputs:
            f.write(f"{inp}\n")
        for out in outputs:
            f.write(f"{out}\n")
        for lhs, rhs0, rhs1 in ands:
            f.write(f"{lhs} {rhs0} {rhs1}\n")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(1)
        
    input_path = sys.argv[1]
    output_path = sys.argv[2]
    
    if os.path.isdir(input_path):
        os.makedirs(output_path, exist_ok=True)
        for filename in os.listdir(input_path):
            if filename.endswith('.aag'):
                in_file = os.path.join(input_path, filename)
                out_name = filename.replace('test_', 'output_')
                out_file = os.path.join(output_path, out_name)
                
                M, I, L, O, A, inputs, outputs, ands = read_aag(in_file)
                o_M, o_I, o_L, o_O, o_A, o_inputs, o_outputs, o_ands = optimize_aig(M, I, L, O, A, inputs, outputs, ands)
                write_aag(out_file, o_M, o_I, o_L, o_O, o_A, o_inputs, o_outputs, o_ands)
    else:
        M, I, L, O, A, inputs, outputs, ands = read_aag(input_path)
        o_M, o_I, o_L, o_O, o_A, o_inputs, o_outputs, o_ands = optimize_aig(M, I, L, O, A, inputs, outputs, ands)
        write_aag(output_path, o_M, o_I, o_L, o_O, o_A, o_inputs, o_outputs, o_ands)