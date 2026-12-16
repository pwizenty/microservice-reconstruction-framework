import de.fhdo.lemma.servicedsl.diagram.ServiceGraph;
import de.fhdo.lemma.servicedsl.diagram.ServiceModelReader;
import de.fhdo.lemma.servicedsl.smells.AccessResult;
import de.fhdo.lemma.servicedsl.smells.InsufficientAccessControlDetector;
import de.fhdo.lemma.servicedsl.smells.refactoring.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;

/** Headless stand-in for the §3.1 quickfix: detect, build the request for one cause, propose, record, apply.
 *  args: models sourceRoot recordRoot keepOpen(comma list or "none") causeId plugin cli model */
public class E2eAccessProposer {
    public static void main(String[] args) throws Exception {
        Path models = Paths.get(args[0]);
        String sourceRoot = args[1];
        Path recordRoot = Paths.get(args[2]);
        String keepOpenArg = args[3];
        String causeId = args[4];
        Path plugin = Paths.get(args[5]);
        String cli = args[6];
        String model = args[7];

        List<Path> serviceModels;
        try (Stream<Path> s = Files.walk(models)) {
            serviceModels = s.filter(p -> p.toString().endsWith(".services")).sorted().collect(Collectors.toList());
        }
        ServiceGraph graph = new ServiceModelReader().read(serviceModels);
        AccessResult result = new InsufficientAccessControlDetector().detect(graph);
        List<String> keepOpen = "none".equals(keepOpenArg) ? Collections.emptyList()
            : Arrays.asList(keepOpenArg.split(","));
        List<RefactoringRequest> requests = RefactoringRequests.ofAccess(result, sourceRoot,
            "lemma-smell-refactoring:resolve-insufficient-access-control", keepOpen);
        RefactoringRequest request = requests.stream().filter(r -> causeId.equals(r.getRootCauseId())).findFirst().orElse(null);
        if (request == null) {
            System.out.println("NO_REQUEST for " + causeId + "; causes present: "
                + requests.stream().map(RefactoringRequest::getRootCauseId).collect(Collectors.joining(", ")));
            System.exit(3);
        }
        request.setCliCommand(cli);
        request.setBase(ProposalApplier.headOf(sourceRoot));
        System.out.println("REQUEST " + request.getRootCauseId() + " findings=" + request.findingCount()
            + " keepOpen=" + request.getKeepOpen() + " base=" + request.getBase());

        Proposal proposal = new ClaudeCliProposer(model, plugin, 45).propose(request);
        String skillText = new String(Files.readAllBytes(
            plugin.resolve("skills").resolve("resolve-insufficient-access-control").resolve("SKILL.md")), StandardCharsets.UTF_8);
        Path folder = ProposalRecord.write(recordRoot, request, proposal, skillText);
        System.out.println("RECORD " + folder);
        if (proposal.getFailure() != null && !proposal.getFailure().isEmpty()) {
            System.out.println("PROPOSAL_FAILED " + proposal.getFailure());
            System.exit(4);
        }
        System.out.println("PATCH_LINES " + proposal.getPatch().split("\n").length);

        RecordedProposal recorded = RecordedProposal.at(folder);
        String refusal = ProposalApplication.refusal(recorded, ProposalApplier.headOf(sourceRoot),
            ProposalApplier.applies(sourceRoot, recorded.getPatch()));
        if (refusal != null) {
            System.out.println("APPLY_REFUSED " + refusal);
            System.exit(5);
        }
        ProposalApplier.Outcome outcome = ProposalApplier.apply(recorded, sourceRoot, null, true, null);
        System.out.println("APPLY " + String.join("; ", outcome.done)
            + (outcome.failure == null ? "" : " FAILURE " + outcome.failure));
        if (!outcome.isSuccess()) System.exit(6);
        System.out.println("COMMIT " + ProposalApplier.headOf(sourceRoot));
    }
}
