# Export / Import

Use **Export / Import** to move route definitions between Fluxomni instances, restore route settings you have reviewed, or save a copy before major changes.

Open **Settings**, then **Export / Import**. Use it to back up all routes and to preview an import. To export one route, use **Export route** on its route page.

## Export route definitions

The **Export** tab shows all routes and settings as JSON. Select **Copy JSON** or **Download JSON**. Store exported files securely: route definitions can contain destination addresses and operational configuration.

![The Export / Import settings section with all routes and settings as JSON](../images/user-guide/export-import.jpg)

Use an export before changing many routes or when preparing a migration. The export contains route-definition data; it does not create accounts or restore passwords on import.

From 26.4.2 the export does not hold the Google Drive API key. The key stays on the server. After an import into another Fluxomni, enter the key again in [Settings → Artifacts → Google Drive](settings.md#google-drive).

## Preview an import

1. Open **Settings**, then **Export / Import**, and select **Import**.
2. Paste exported JSON or upload a `.json` file.
3. Select the import options, then preview the proposed changes.
4. Review every route, settings change, warning, and error before applying.

The preview simulates changes before Fluxomni saves them. Outputs are matched by destination URL, so changing a destination can appear as one output removed and another created. When the pasted text is the same as the state now, a line says that there is nothing to import.

![The import preview with one changed route, before Apply](../images/user-guide/export-import-preview.jpg)

An import always takes the sources of a route from the text. A backup that is not in the text is removed, and its address and key stop working.

## Apply changes safely

By default, import preserves definitions that are not present in the submitted JSON. Select **Replace everything** (**Replace existing definitions** in the Classic look) only when the imported JSON is intended to remove definitions missing from the JSON. Settings that are not in the text then go back to the defaults.

An import keeps the saved Google Drive API key when the text has no key, also with replace. An export made before 26.4.2 can still hold a key, and an import of it sets that key.

If the preview includes dangerous changes, type `APPLY` to enable **Apply**. If imported owner IDs do not exist on the destination instance, you can preview a username-based owner mapping for existing local users.

After applying, download or copy the import report and confirm the affected routes in [Routes](routes.md).

## Next steps

- [Routes](routes.md) — verify inputs, outputs, and execution after an import
- [Settings](settings.md#users) — review local users and route ownership
- [Backup & Restore](../getting-started/backup.md) — back up application state and `.env`, not only route definitions
