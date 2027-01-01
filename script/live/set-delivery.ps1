if ($platform -ne '小红书' -or $m.PSObject.Properties['wallpaperTargets'] -or
    $m.PSObject.Properties['wallpaperTarget'] -or $m.PSObject.Properties['delivery']) {
    throw 'Live is iPhone / 小红书 only. Omit static wallpaperTargets, wallpaperTarget and delivery.'
}
$format = 'LIVP'
$deliveryLabel = 'iPhone 实况锁屏'
$filesPerWork = 1
$publicationCount = 3 * $m.count
$deliveryDirectories = @('motion','publish/xhs/live')
