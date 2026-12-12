import java.nio.file.Path;
import java.util.*;
import org.junit.platform.engine.discovery.DiscoverySelectors;
import org.junit.platform.launcher.*;
import org.junit.platform.launcher.core.*;
import com.google.gson.Gson;

/** Controlled discovery only: no launcher.execute call and no runtime-count claim. */
public class JUnitDiscovery {
    public static void main(String[] args) {
        var request=LauncherDiscoveryRequestBuilder.request()
            .selectors(DiscoverySelectors.selectClasspathRoots(Set.of(Path.of(args[0])))).build();
        TestPlan plan=LauncherFactory.create().discover(request);
        List<Map<String,Object>> records=new ArrayList<>();
        for(TestIdentifier root:plan.getRoots())for(TestIdentifier item:plan.getDescendants(root)) {
            Map<String,Object> row=new LinkedHashMap<>();
            row.put("uniqueId",item.getUniqueId());row.put("displayName",item.getDisplayName());
            row.put("isTest",item.isTest());row.put("isContainer",item.isContainer());
            row.put("source",item.getSource().map(Object::toString).orElse(""));records.add(row);
        }
        System.out.println(new Gson().toJson(Map.of("status","DISCOVERY_COMPLETED","runtimeInstances","NOT_ESTABLISHED","records",records)));
    }
}
