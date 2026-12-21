import de.fhdo.lemma.operationdsl.diagram.OperationGraph;
import de.fhdo.lemma.operationdsl.diagram.OperationModelReader;
import de.fhdo.lemma.servicedsl.smells.ExposureResult;
import de.fhdo.lemma.servicedsl.smells.PubliclyAccessibleDetector;
import de.fhdo.lemma.servicedsl.smells.refactoring.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;

/** Headless stand-in for the §3.2 quickfix: detect, build the one request for the deployment, propose, record, apply.
 *  args: models sourceRoot recordRoot keepOnHost(comma list or "none") plugin cli model */
public class E2eExposureProposer {
    public static void main(String[] args) throws Exception {
        Path models = Paths.get(args[0]);
        String sourceRoot = args[1];
        Path recordRoot = Paths.get(args[2]);
        String keepArg = args[3];
        Path plugin = Paths.get(args[4]);
        String cli = args[5];
        String model = args[6];

        List<Path> operationModels;
        try (Stream<Path> s = Files.walk(models)) {
            operationModels = s.filter(p -> p.toString().endsWith(".operation")).sorted().collect(Collectors.toList());
        }
        OperationGraph deployment = new OperationModelReader().read(operationModels);
        ExposureResult result = new PubliclyAccessibleDetector().detect(deployment);
        List<String> keepOnHost = "none".equals(keepArg) ? Collections.emptyList() : Arrays.asList(keepArg.split(","));
        List<RefactoringRequest> requests = RefactoringRequests.ofExposure(result, sourceRoot,
            "lemma-smell-refactoring:resolve-publicly-accessible-microservices", keepOnHost);
        if (requests.isEmpty()) {
            System.out.println("NO_REQUEST: nothing reachable from outside");
            System.exit(3);
        }
        RefactoringRequest request = requests.get(0);
        request.setCliCommand(cli);
        request.setBase(ProposalApplier.headOf(sourceRoot));
        System.out.println("REQUEST " + request.getRootCauseId() + " findings=" + request.findingCount()
            + " keepOnHost=" + request.getKeepOnHost() + " base=" + request.getBase());

        Proposal proposal = new ClaudeCliProposer(model, plugin, 45).propose(request);
        String skillText = new String(Files.readAllBytes(
            plugin.resolve("skills").resolve("resolve-publicly-accessible-microservices").resolve("SKILL.md")), StandardCharsets.UTF_8);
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
