import math


def display_name_mismatch(sender):
    components = sender.split('<')
    display_name = components[0].strip(" \"")
    display_name = display_name.split()
    #print(components)
    if len(components) == 1 or not display_name:
        return 0
    for name_part in display_name:
        if name_part.lower() in components[1].lower() and len(name_part) > 2:
            return 0
    return 1
