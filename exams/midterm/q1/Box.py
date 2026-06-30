import re

class Box:
    def __init__(self, name, box_type, operations, next_boxes):
        self.name = name
        self.box_type = box_type
        self.operations = operations
        self.next_boxes = next_boxes

    def execute(self, state):
        next_box = None
        
        if self.box_type == 'STATE':
            next_box = self.next_boxes.get('default')
            
        elif self.box_type == 'CONDITIONAL':
            for op in self.operations:
                if "=" in op:
                    lhs, rhs = op.split("=")
                    lhs = lhs.strip()
                    rhs = rhs.strip()
                    
                    state[lhs] = eval(rhs, {}, state)
                    
            next_box = self.next_boxes.get('default')
            
        elif self.box_type == 'DECISION':
            condition = self.operations[0].strip()
            condition_py = re.sub(r'\|([a-zA-Z0-9_]+)', r'(\1 != 0)', condition)
            
            try:
                eval_result = eval(condition_py, {}, state)
                result = 1 if eval_result else 0
            except Exception as e:
                print(f"Error evaluating condition '{condition_py}' in {self.name}: {e}")
                result = 0
                
            next_box = self.next_boxes.get(str(result))
            
        return next_box