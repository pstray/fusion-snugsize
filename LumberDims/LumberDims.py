import adsk.core, adsk.fusion, traceback
import numpy as np

app = adsk.core.Application.get()
ui = app.userInterface
handlers = []

COMMAND_ID = 'toggleLumberDimsAutoUpdate'
ATTRIBUTE_GROUP = 'LumberDims'
ATTRIBUTE_NAME = 'Size'
ATTRIBUTE_AUTO = 'AutoUpdate'

# === PCA OBB Calculation ===
def get_vertices(body):
    verts = []
    for face in body.faces:
        for loop in face.loops:
            for edge in loop.edges:
                start = edge.startVertex.geometry
                end = edge.endVertex.geometry
                verts.append([start.x, start.y, start.z])
                verts.append([end.x, end.y, end.z])
    return np.unique(np.array(verts), axis=0)

def compute_obb(points):
    centroid = np.mean(points, axis=0)
    centered = points - centroid
    u, s, vh = np.linalg.svd(centered, full_matrices=False)
    rotation = vh.T
    rotated = centered @ rotation
    min_bounds = rotated.min(axis=0)
    max_bounds = rotated.max(axis=0)
    size = max_bounds - min_bounds
    return size

def store_obb_attribute(component):
    try:
        bodies = component.bRepBodies
        if bodies.count == 0:
            return
        largest_body = max(bodies, key=lambda b: b.volume)
        points = get_vertices(largest_body)
        if len(points) < 3:
            return
        size = compute_obb(points)
        units_mgr = app.activeProduct.unitsManager
        size_mm = [units_mgr.convert(v, units_mgr.defaultLengthUnits, 'mm') for v in size]
        desc = f"{size_mm[0]:.2f}mm x {size_mm[1]:.2f}mm x {size_mm[2]:.2f}mm"

        component.attributes.add(ATTRIBUTE_GROUP, ATTRIBUTE_NAME, desc)
        if ui:
            ui.messageBox(f"Updated OBB for {component.name}:\n{desc}")
    except:
        if ui:
            ui.messageBox(traceback.format_exc())

# === Command: Toggle AutoUpdate ===
class ToggleOBBCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        cmd = args.command
        inputs = cmd.commandInputs
        sel = adsk.core.SelectionCommandInput.cast(inputs.addSelectionInput('compSel', 'Component', 'Select a component'))
        sel.addSelectionFilter('Occurrences')
        sel.setSelectionLimits(1, 1)

        on_execute = ToggleOBBCommandExecuteHandler()
        cmd.execute.add(on_execute)
        handlers.append(on_execute)

class ToggleOBBCommandExecuteHandler(adsk.core.CommandEventHandler):
    def notify(self, args):
        try:
            inputs = args.firingEvent.sender.commandInputs
            sel_input = inputs.itemById('compSel')
            if not sel_input or sel_input.selectionCount == 0:
                return
            occ = adsk.fusion.Occurrence.cast(sel_input.selection(0).entity)
            attribs = occ.component.attributes
            auto_attr = attribs.itemByName(ATTRIBUTE_GROUP, ATTRIBUTE_AUTO)
            if auto_attr:
                attribs.itemByName(ATTRIBUTE_GROUP, ATTRIBUTE_AUTO).deleteMe()
                if ui:
                    ui.messageBox(f"Auto OBB disabled for {occ.name}")
            else:
                attribs.add(ATTRIBUTE_GROUP, ATTRIBUTE_AUTO, 'true')
                store_obb_attribute(occ.component)
                if ui:
                    ui.messageBox(f"Auto OBB enabled for {occ.name}")
        except:
            if ui:
                ui.messageBox('Error during toggle:\n' + traceback.format_exc())

# === Add-in Entry Points ===
def run(context):
    try:
        cmd_defs = ui.commandDefinitions
        if not cmd_defs.itemById(COMMAND_ID):
            cmd_def = cmd_defs.addButtonDefinition(
                COMMAND_ID, 'Toggle OBB Auto-Update',
                'Toggle automatic OBB attribute setting on component geometry change.', '', '')
            on_command_created = ToggleOBBCommandCreatedHandler()
            cmd_def.commandCreated.add(on_command_created)
            handlers.append(on_command_created)

        # Add to component context menu
        cm = ui.workspacePanels.itemById('SolidScriptsAddinsPanel')
        control = cm.controls.addCommand(cmd_def)
        control.isVisible = True

    except:
        if ui:
            ui.messageBox('Failed in run:\n' + traceback.format_exc())

def stop(context):
    try:
        cmd_defs = ui.commandDefinitions
        cmd_def = cmd_defs.itemById(COMMAND_ID)
        if cmd_def:
            cmd_def.deleteMe()

        cm = ui.workspacePanels.itemById('SolidScriptsAddinsPanel')
        ctrl = cm.controls.itemById(COMMAND_ID)
        if ctrl:
            ctrl.deleteMe()

    except:
        if ui:
            ui.messageBox('Failed in stop:\n' + traceback.format_exc())
